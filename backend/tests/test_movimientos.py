"""Movimientos (HU-09..HU-14): entrada, salida, traslado, inmutabilidad, AJUSTE e historial."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import eventos
from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.producto import Producto

M = "/api/v1/movimientos"
CORREGIR = f"{M}/{{}}/corregir"  # P-26: el original va en la ruta
ROLES = ["admin", "supervisor", "operario", "consulta"]
SOLO_ESCRIBEN = ["admin", "supervisor", "operario"]
STOCK_INSUFICIENTE = "Stock insuficiente en la ubicación de origen: disponible {}, solicitado {}"


@pytest.fixture
def crear_producto(db: Session) -> Callable[..., Producto]:
    def _crear(
        sku: str = "P1", peso_kg: str = "1", lado_m: str = "0.1", decimales: bool = False
    ) -> Producto:
        p = Producto(
            sku=sku,
            nombre=f"Producto {sku}",
            categoria="General",
            largo_m=Decimal(lado_m),
            ancho_m=Decimal(lado_m),
            alto_m=Decimal(lado_m),
            peso_kg=Decimal(peso_kg),
            permite_decimales=decimales,
        )
        db.add(p)
        db.commit()
        return p

    return _crear


@pytest.fixture
def mundo(crear_producto, crear_nivel, usuarios):
    """Producto P1 (1 kg, 0,001 m³) y dos niveles amplios A (n1) y B (n2)."""

    class Mundo:
        producto = crear_producto()
        a = crear_nivel(numero=1)
        b = crear_nivel(numero=2)

    return Mundo


def stock(db: Session, producto: Producto, nivel: Nivel) -> Decimal:
    db.expire_all()
    fila = db.get(Inventario, (producto.id, nivel.id))
    return Decimal(0) if fila is None else fila.cantidad


def n_movs(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Movimiento)) or 0


def entrada(p: Producto, n: Nivel, cantidad: object = 10, **extra: object) -> dict:
    return {
        "tipo": "ENTRADA",
        "producto_id": p.id,
        "cantidad": cantidad,
        "destino_nivel_id": n.id,
        **extra,
    }


def salida(p: Producto, n: Nivel, cantidad: object = 4) -> dict:
    return {"tipo": "SALIDA", "producto_id": p.id, "cantidad": cantidad, "origen_nivel_id": n.id}


def traslado(p: Producto, o: Nivel, d: Nivel, cantidad: object = 3) -> dict:
    return {
        "tipo": "TRASLADO",
        "producto_id": p.id,
        "cantidad": cantidad,
        "origen_nivel_id": o.id,
        "destino_nivel_id": d.id,
    }


def crear(client: TestClient, headers, cuerpo: dict, rol: str = "operario"):
    return client.post(M, json=cuerpo, headers=headers(rol))


def ajustar(
    client: TestClient, headers, ref: int, motivo: str = "Error de captura", rol="supervisor"
):
    return client.post(CORREGIR.format(ref), json={"motivo": motivo}, headers=headers(rol))


# --- AC-12 / AC-13 / AC-15 ---


def test_ac_12_operario_registra_entrada_y_suma_stock(client, headers, db, mundo, usuarios):
    r = crear(client, headers, entrada(mundo.producto, mundo.a), "operario")
    assert r.status_code == 201, r.text
    cuerpo = r.json()
    assert cuerpo["tipo"] == "ENTRADA" and cuerpo["cantidad"] == 10
    assert cuerpo["origen"] is None and cuerpo["destino"]["id"] == mundo.a.id
    assert cuerpo["usuario"]["username"] == "operario1" and cuerpo["fecha"].endswith(
        ("Z", "+00:00")
    )
    assert stock(db, mundo.producto, mundo.a) == 10
    mov = db.get(Movimiento, cuerpo["id"])
    assert mov.usuario_id == usuarios["operario"].id and mov.destino_nivel_id == mundo.a.id
    assert abs(datetime.now(UTC) - cuerpo_a_fecha(cuerpo["fecha"])) < timedelta(minutes=1)


def cuerpo_a_fecha(texto: str) -> datetime:
    return datetime.fromisoformat(texto)


def test_ac_13_salida_descuenta_y_guarda_origen(client, headers, db, mundo):
    crear(client, headers, entrada(mundo.producto, mundo.a))
    r = crear(client, headers, salida(mundo.producto, mundo.a, 4))
    assert r.status_code == 201 and r.json()["destino"] is None
    assert r.json()["origen"]["ruta"] == "Zona A › Pasillo 1 › Estante E1 › Nivel 1"
    assert stock(db, mundo.producto, mundo.a) == 6


def test_ac_15_traslado_mueve_y_no_cambia_el_total(client, headers, db, mundo):
    crear(client, headers, entrada(mundo.producto, mundo.a))
    r = crear(client, headers, traslado(mundo.producto, mundo.a, mundo.b, 3))
    assert r.status_code == 201
    assert r.json()["origen"]["id"] == mundo.a.id and r.json()["destino"]["id"] == mundo.b.id
    assert stock(db, mundo.producto, mundo.a) == 7 and stock(db, mundo.producto, mundo.b) == 3


# --- AC-14 (RN-01) ---


def test_salida_stock_insuficiente_devuelve_400(client, headers, db, mundo):
    crear(client, headers, entrada(mundo.producto, mundo.a, 5))
    antes = n_movs(db)
    r = crear(client, headers, salida(mundo.producto, mundo.a, 6))
    assert r.status_code == 400 and r.json()["detail"] == STOCK_INSUFICIENTE.format(5, 6)
    assert stock(db, mundo.producto, mundo.a) == 5 and n_movs(db) == antes


def test_ac_14_traslado_y_traslados_sucesivos_no_dejan_stock_negativo(client, headers, db, mundo):
    crear(client, headers, entrada(mundo.producto, mundo.a, 5))
    assert crear(client, headers, traslado(mundo.producto, mundo.a, mundo.b, 6)).status_code == 400
    assert crear(client, headers, traslado(mundo.producto, mundo.a, mundo.b, 3)).status_code == 201
    r = crear(client, headers, traslado(mundo.producto, mundo.a, mundo.b, 3))
    assert r.status_code == 400 and r.json()["detail"] == STOCK_INSUFICIENTE.format(2, 3)
    assert stock(db, mundo.producto, mundo.a) == 2 and stock(db, mundo.producto, mundo.b) == 3
    assert n_movs(db) == 2


def test_salida_de_nivel_sin_inventario_cuenta_como_disponible_cero(client, headers, db, mundo):
    r = crear(client, headers, salida(mundo.producto, mundo.b, 1))
    assert r.status_code == 400 and r.json()["detail"] == STOCK_INSUFICIENTE.format(0, 1)
    assert db.get(Inventario, (mundo.producto.id, mundo.b.id)) is None  # nada queda del intento


# --- AC-16 (RN-02) ---


def test_ac_16_traslado_al_mismo_nivel_devuelve_422(client, headers, db, mundo):
    crear(client, headers, entrada(mundo.producto, mundo.a))
    antes = n_movs(db)
    r = crear(client, headers, traslado(mundo.producto, mundo.a, mundo.a))
    assert r.status_code == 422
    assert r.json()["errores"][0]["mensaje"] == (
        "La ubicación de origen y la de destino deben ser distintas"
    )
    assert n_movs(db) == antes


# --- AC-17 (RN-03) ---


@pytest.mark.parametrize("limite", ["kg", "m3"])
def test_ac_17_capacidad_excedida_devuelve_400(
    client, headers, db, crear_producto, crear_nivel, usuarios, limite
):
    # kg: 5 kg por unidad, capacidad 50 kg (10 uds); m³: 0,001 por unidad, capacidad 0,01 (10 uds)
    producto = crear_producto("CAP", peso_kg="5" if limite == "kg" else "0.1")
    llena = crear_nivel(
        capacidad_kg=50 if limite == "kg" else 1000,
        capacidad_m3="0.01" if limite == "m3" else 10,
        numero=1,
    )
    otra = crear_nivel(numero=2)
    assert crear(client, headers, entrada(producto, llena, 10)).status_code == 201  # 100 %: válido
    crear(client, headers, entrada(producto, otra, 3))
    antes = n_movs(db)
    for cuerpo in (entrada(producto, llena, 1), traslado(producto, otra, llena, 1)):
        r = crear(client, headers, cuerpo)
        unidad = "kg" if limite == "kg" else "m³"
        assert r.status_code == 400, r.text
        assert r.json()["detail"].startswith("Capacidad excedida en el nivel Zona A › Pasillo 1")
        assert f"{unidad} de" in r.json()["detail"]
    assert stock(db, producto, llena) == 10 and stock(db, producto, otra) == 3
    assert n_movs(db) == antes


def test_capacidad_considera_a_otros_productos_del_nivel(
    client, headers, crear_producto, crear_nivel, usuarios
):
    nivel = crear_nivel(capacidad_kg=10, numero=1)
    uno, otro = crear_producto("U1", peso_kg="2"), crear_producto("U2", peso_kg="2")
    assert crear(client, headers, entrada(uno, nivel, 3)).status_code == 201  # 6 kg
    r = crear(client, headers, entrada(otro, nivel, 3))  # 12 kg
    assert r.status_code == 400
    assert (
        r.json()["detail"]
        == "Capacidad excedida en el nivel Zona A › Pasillo 1 › Estante E1 › Nivel 1: 12 kg de 10 kg"
    )


# --- AC-18 / RN-05 ---


def test_ac_18_todo_movimiento_tiene_usuario_fecha_cantidad_y_ubicaciones(
    client, headers, db, mundo
):
    p, a, b = mundo.producto, mundo.a, mundo.b
    crear(client, headers, entrada(p, a))
    crear(client, headers, salida(p, a, 1))
    crear(client, headers, traslado(p, a, b, 2))
    for m in db.scalars(select(Movimiento)):
        assert m.usuario_id and m.fecha is not None and m.cantidad > 0
        assert (m.origen_nivel_id is not None) == (m.tipo in ("SALIDA", "TRASLADO"))
        assert (m.destino_nivel_id is not None) == (m.tipo in ("ENTRADA", "TRASLADO"))


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"tipo": "ENTRADA", "producto_id": 1, "destino_nivel_id": 1},  # sin cantidad
        {"tipo": "ENTRADA", "producto_id": 1, "cantidad": 1},  # sin destino
        {"tipo": "SALIDA", "producto_id": 1, "cantidad": 1},  # sin origen
        {"tipo": "TRASLADO", "producto_id": 1, "cantidad": 1, "origen_nivel_id": 1},
        {"tipo": "ENTRADA", "producto_id": 1, "cantidad": 0, "destino_nivel_id": 1},
        {"tipo": "ENTRADA", "producto_id": 1, "cantidad": -2, "destino_nivel_id": 1},
        {"tipo": "AJUSTE", "producto_id": 1, "cantidad": 1, "destino_nivel_id": 1},
        {"producto_id": 1, "cantidad": 1, "destino_nivel_id": 1},  # sin tipo
    ],
)
def test_ac_18_movimiento_incompleto_o_invalido_devuelve_422(client, headers, db, mundo, cuerpo):
    r = crear(client, headers, cuerpo)
    assert r.status_code == 422 and r.json()["detail"] == "Datos inválidos"
    assert n_movs(db) == 0


@pytest.mark.parametrize("campo", ["usuario_id", "fecha"])
def test_rn_05_usuario_y_fecha_no_vienen_del_cliente(client, headers, db, mundo, campo):
    extra = {"usuario_id": 1} if campo == "usuario_id" else {"fecha": "2020-01-01T00:00:00Z"}
    r = crear(client, headers, entrada(mundo.producto, mundo.a, **extra))
    assert r.status_code == 422 and r.json()["errores"][0]["mensaje"] == "Campo no permitido"
    assert n_movs(db) == 0


def test_producto_o_nivel_inexistente_o_inactivo_devuelve_404(client, headers, db, mundo):
    p, a = mundo.producto, mundo.a
    assert crear(client, headers, {**entrada(p, a), "producto_id": 999}).status_code == 404
    r = crear(client, headers, {**entrada(p, a), "destino_nivel_id": 999})
    assert r.status_code == 404 and r.json()["detail"] == "Nivel 999 no encontrado"
    a.activo = False
    db.commit()
    assert crear(client, headers, entrada(p, a)).status_code == 404
    a.activo = True
    p.activo = False
    db.commit()
    assert crear(client, headers, entrada(p, a)).status_code == 404
    assert n_movs(db) == 0


# --- AC-57 / AC-58 ---


@pytest.mark.parametrize("operacion", ["entrada", "salida", "traslado"])
def test_ac_57_decimales_en_producto_entero_devuelven_422(client, headers, db, mundo, operacion):
    p, a, b = mundo.producto, mundo.a, mundo.b
    crear(client, headers, entrada(p, a, 10))
    cuerpo = {
        "entrada": entrada(p, a, "2.5"),
        "salida": salida(p, a, 2.5),
        "traslado": traslado(p, a, b, 2.5),
    }[operacion]
    r = crear(client, headers, cuerpo)
    assert r.status_code == 422
    assert r.json()["detail"] == "Este producto solo admite cantidades enteras"
    assert stock(db, p, a) == 10 and n_movs(db) == 1


def test_ac_58_producto_con_decimales_acepta_hasta_3_y_aplica_rn_01(
    client, headers, db, crear_producto, crear_nivel, usuarios
):
    cable = crear_producto("CAB", decimales=True)
    nivel = crear_nivel()
    r = crear(client, headers, entrada(cable, nivel, 2.5))
    assert r.status_code == 201 and r.json()["cantidad"] == 2.5
    assert crear(client, headers, entrada(cable, nivel, "0.0005")).status_code == 422
    assert crear(client, headers, entrada(cable, nivel, "0.001")).status_code == 201  # 2,501
    r = crear(client, headers, salida(cable, nivel, "2.502"))
    assert r.status_code == 400 and r.json()["detail"] == STOCK_INSUFICIENTE.format(
        "2.501", "2.502"
    )
    assert stock(db, cable, nivel) == Decimal("2.501")


# --- AC-19 / RN-04 ---


@pytest.mark.parametrize("metodo", ["PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("rol", ROLES)
def test_ac_19_movimientos_no_se_modifican_405_y_el_original_no_cambia(
    client, headers, db, mundo, metodo, rol
):
    mov = crear(client, headers, entrada(mundo.producto, mundo.a)).json()
    r = client.request(metodo, f"{M}/{mov['id']}", json={"cantidad": 99}, headers=headers(rol))
    assert r.status_code == 405
    assert r.json() == {
        "detail": "Los movimientos no se pueden modificar ni eliminar; registre un AJUSTE"
    }
    assert client.get(f"{M}/{mov['id']}", headers=headers("admin")).json() == mov
    assert stock(db, mundo.producto, mundo.a) == 10


def test_405_tambien_sin_token_y_en_otras_rutas_usa_mensaje_generico(client, headers):
    assert client.delete(f"{M}/1").status_code == 405  # sin token: la ruta se resuelve antes
    r = client.delete("/api/v1/salud", headers=headers("admin"))
    assert r.status_code == 405 and r.json() == {"detail": "Método no permitido"}


def test_rn_04_el_orm_rechaza_modificar_o_borrar_un_movimiento(client, headers, db, mundo):
    mov = crear(client, headers, entrada(mundo.producto, mundo.a)).json()
    fila = db.get(Movimiento, mov["id"])
    fila.cantidad = Decimal(99)
    with pytest.raises(RuntimeError, match="no se pueden modificar"):
        db.flush()
    db.rollback()
    db.delete(db.get(Movimiento, mov["id"]))
    with pytest.raises(RuntimeError, match="no se pueden modificar"):
        db.flush()
    db.rollback()
    assert db.get(Movimiento, mov["id"]).cantidad == 10


# --- AC-20 / AC-21 / AC-61 / AC-62 (RN-12) ---


@pytest.mark.parametrize("rol", ["supervisor", "admin"])
def test_ac_20_supervisor_y_admin_corrigen_con_ajuste_y_el_original_no_cambia(
    client, headers, db, mundo, rol
):
    original = crear(client, headers, entrada(mundo.producto, mundo.a, 10)).json()
    r = ajustar(client, headers, original["id"], "Se registró por error", rol)
    assert r.status_code == 201, r.text
    aj = r.json()
    assert (
        aj["tipo"] == "AJUSTE" and aj["cantidad"] == 10 and aj["motivo"] == "Se registró por error"
    )
    assert aj["movimiento_ref_id"] == original["id"]
    assert aj["origen"]["id"] == mundo.a.id and aj["destino"] is None  # inverso de una ENTRADA
    assert stock(db, mundo.producto, mundo.a) == 0
    despues = client.get(f"{M}/{original['id']}", headers=headers("admin")).json()
    assert {**despues, "ajustado_por_id": None} == original  # solo cambia el enlace calculado
    assert despues["ajustado_por_id"] == aj["id"]


def test_ac_20_inverso_de_salida_y_de_traslado(client, headers, db, mundo):
    p, a, b = mundo.producto, mundo.a, mundo.b
    crear(client, headers, entrada(p, a, 10))
    s = crear(client, headers, salida(p, a, 4)).json()
    t = crear(client, headers, traslado(p, a, b, 3)).json()
    assert ajustar(client, headers, s["id"]).json()["destino"]["id"] == a.id
    assert stock(db, p, a) == 7  # 10 - 4 - 3 + 4
    aj = ajustar(client, headers, t["id"]).json()
    assert aj["origen"]["id"] == b.id and aj["destino"]["id"] == a.id
    assert stock(db, p, a) == 10 and stock(db, p, b) == 0


def test_ac_20_ajuste_que_deja_stock_negativo_devuelve_400_y_no_se_inserta(
    client, headers, db, mundo
):
    entrada_id = crear(client, headers, entrada(mundo.producto, mundo.a, 10)).json()["id"]
    crear(client, headers, salida(mundo.producto, mundo.a, 8))
    antes = n_movs(db)
    r = ajustar(client, headers, entrada_id)
    assert r.status_code == 400 and r.json()["detail"] == STOCK_INSUFICIENTE.format(2, 10)
    assert n_movs(db) == antes and stock(db, mundo.producto, mundo.a) == 2


def test_ac_20_ajuste_que_supera_la_capacidad_devuelve_400(
    client, headers, db, crear_producto, crear_nivel, usuarios
):
    p = crear_producto("CAP2", peso_kg="1")
    nivel = crear_nivel(capacidad_kg=10)
    crear(client, headers, entrada(p, nivel, 10))
    sal = crear(client, headers, salida(p, nivel, 10)).json()
    crear(client, headers, entrada(p, nivel, 5))
    antes = n_movs(db)
    r = ajustar(client, headers, sal["id"])  # devolvería 10 con 5 ya dentro = 15 kg
    assert r.status_code == 400 and "Capacidad excedida" in r.json()["detail"]
    assert n_movs(db) == antes and stock(db, p, nivel) == 5


def test_ac_20_no_hay_aprobacion_previa_el_operario_aplica_de_inmediato(client, headers, db, mundo):
    assert crear(client, headers, entrada(mundo.producto, mundo.a), "operario").status_code == 201
    assert stock(db, mundo.producto, mundo.a) == 10


@pytest.mark.parametrize("rol", ["operario", "consulta"])
def test_ac_21_operario_y_consulta_no_ajustan_403(client, headers, db, mundo, rol):
    original = crear(client, headers, entrada(mundo.producto, mundo.a)).json()
    antes = n_movs(db)
    assert ajustar(client, headers, original["id"], rol=rol).status_code == 403
    assert n_movs(db) == antes


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},
        {"motivo": "  "},
        {"motivo": "ab"},
        {"motivo": None},
    ],
)
def test_ac_21_ajuste_sin_motivo_devuelve_422(client, headers, db, mundo, cuerpo):
    crear(client, headers, entrada(mundo.producto, mundo.a))
    r = client.post(CORREGIR.format(1), json=cuerpo, headers=headers("supervisor"))
    assert r.status_code == 422 and r.json()["detail"] == "Datos inválidos"
    assert n_movs(db) == 1


def test_ac_21_ajuste_de_movimiento_inexistente_devuelve_404(client, headers):
    r = ajustar(client, headers, 999)
    assert r.status_code == 404 and r.json()["detail"] == "Movimiento 999 no encontrado"


def test_ac_61_el_ajuste_es_total_y_no_acepta_cantidad(client, headers, db, mundo):
    original = crear(client, headers, entrada(mundo.producto, mundo.a, 10)).json()
    r = client.post(
        CORREGIR.format(original["id"]),
        json={"motivo": "Parcial", "cantidad": 3},
        headers=headers("supervisor"),
    )
    assert r.status_code == 422 and stock(db, mundo.producto, mundo.a) == 10


def test_ac_61_un_solo_ajuste_por_original_409(client, headers, db, mundo):
    original = crear(client, headers, entrada(mundo.producto, mundo.a)).json()
    primero = ajustar(client, headers, original["id"]).json()
    antes = n_movs(db)
    r = ajustar(client, headers, original["id"])
    assert r.status_code == 409
    assert r.json()["detail"] == (
        f"El movimiento {original['id']} ya fue corregido por el ajuste {primero['id']}"
    )
    assert n_movs(db) == antes


def test_ac_61_un_ajuste_no_se_ajusta_400(client, headers, mundo):
    original = crear(client, headers, entrada(mundo.producto, mundo.a)).json()
    aj = ajustar(client, headers, original["id"]).json()
    r = ajustar(client, headers, aj["id"])
    assert r.status_code == 400
    assert r.json()["detail"] == "No se puede ajustar un movimiento de tipo AJUSTE"


def test_ac_61_caso_eran_8_no_10_conserva_los_tres_movimientos(client, headers, db, mundo):
    p, a = mundo.producto, mundo.a
    error = crear(client, headers, entrada(p, a, 10)).json()
    assert ajustar(client, headers, error["id"], "Eran 8, no 10").status_code == 201
    assert crear(client, headers, entrada(p, a, 8)).status_code == 201
    assert stock(db, p, a) == 8 and n_movs(db) == 3


def test_ac_62_el_backend_expone_lo_que_la_ui_necesita_para_corregir(client, headers, mundo):
    """La ayuda es del frontend; el backend da `ajustado_por_id` y el original por id."""
    original = crear(client, headers, entrada(mundo.producto, mundo.a)).json()
    assert (
        client.get(f"{M}/{original['id']}", headers=headers("supervisor")).json()["ajustado_por_id"]
        is None
    )
    aj = ajustar(client, headers, original["id"]).json()
    assert (
        client.get(f"{M}/{original['id']}", headers=headers("supervisor")).json()["ajustado_por_id"]
        == aj["id"]
    )
    assert (
        client.get(f"{M}/{aj['id']}", headers=headers("supervisor")).json()["movimiento_ref_id"]
        == original["id"]
    )


def test_ajuste_que_devuelve_stock_a_un_nivel_inactivo_devuelve_400(client, headers, db, mundo):
    p, a = mundo.producto, mundo.a
    crear(client, headers, entrada(p, a, 5))
    sal = crear(client, headers, salida(p, a, 5)).json()
    a.activo = False
    db.commit()
    r = ajustar(client, headers, sal["id"])
    assert r.status_code == 400 and r.json()["detail"] == f"El nivel {a.id} está inactivo"
    assert stock(db, p, a) == 0


# --- Permisos de escritura (RN-08, matriz de api.md) ---

ESCRITURAS = [(M, "ENTRADA"), (CORREGIR.format(1), "AJUSTE")]


@pytest.mark.parametrize(("ruta", "_"), ESCRITURAS)
def test_escrituras_sin_token_devuelven_401(client, ruta, _):
    assert client.post(ruta, json={}).status_code == 401


@pytest.mark.parametrize("rol", ["consulta"])
def test_rn_08_consulta_no_registra_movimientos_403(client, headers, db, mundo, rol):
    r = crear(client, headers, entrada(mundo.producto, mundo.a), rol)
    assert r.status_code == 403 and n_movs(db) == 0


@pytest.mark.parametrize("rol", SOLO_ESCRIBEN)
@pytest.mark.parametrize("tipo", ["ENTRADA", "SALIDA", "TRASLADO"])
def test_matriz_admin_supervisor_y_operario_registran_los_tres_tipos(
    client, headers, mundo, rol, tipo
):
    p, a, b = mundo.producto, mundo.a, mundo.b
    crear(client, headers, entrada(p, a, 10), rol)
    cuerpo = {"ENTRADA": entrada(p, a), "SALIDA": salida(p, a), "TRASLADO": traslado(p, a, b)}[tipo]
    assert crear(client, headers, cuerpo, rol).status_code == 201


# --- AC-22 / AC-73: historial ---


@pytest.fixture
def historial(client, headers, mundo, crear_producto, crear_nivel):
    otro = crear_producto("P2")
    c = crear_nivel(zona="Z", numero=1)
    p, a, b = mundo.producto, mundo.a, mundo.b
    crear(client, headers, entrada(p, a, 10), "operario")
    crear(client, headers, entrada(otro, c, 5), "supervisor")
    crear(client, headers, salida(p, a, 2), "operario")
    crear(client, headers, traslado(p, a, b, 3), "admin")
    return mundo, otro, c


def ids(r) -> list[int]:
    assert r.status_code == 200, r.text
    return [m["id"] for m in r.json()["items"]]


def test_ac_22_historial_ordenado_por_fecha_desc_y_paginado(client, headers, historial):
    r = client.get(M, headers=headers("admin"))
    assert r.json()["total"] == 4 and ids(r) == [4, 3, 2, 1]
    p1 = client.get(M, params={"pagina": 1, "tamano": 3}, headers=headers("admin")).json()
    p2 = client.get(M, params={"pagina": 2, "tamano": 3}, headers=headers("admin")).json()
    assert [m["id"] for m in p1["items"]] == [4, 3, 2] and [m["id"] for m in p2["items"]] == [1]
    assert (p1["total"], p1["pagina"], p1["tamano"]) == (4, 1, 3)


def test_ac_22_filtros_por_producto_nivel_zona_usuario_y_tipo(client, headers, historial, usuarios):
    mundo, otro, _ = historial
    get = lambda **q: ids(client.get(M, params=q, headers=headers("supervisor")))
    assert get(producto_id=otro.id) == [2]
    assert get(nivel_id=mundo.a.id) == [4, 3, 1]  # origen o destino
    assert get(nivel_id=mundo.b.id) == [4]
    assert get(usuario_id=usuarios["operario"].id) == [3, 1]
    assert get(tipo="TRASLADO") == [4] and get(tipo="ENTRADA") == [2, 1]
    assert get(
        tipo="SALIDA", producto_id=mundo.producto.id, usuario_id=usuarios["operario"].id
    ) == [3]
    assert get(producto_id=mundo.producto.id, usuario_id=usuarios["supervisor"].id) == []


def test_ac_22_filtro_por_zona(client, headers, db, historial):
    from app.models.zona import Zona

    zona_z = db.scalar(select(Zona).where(Zona.codigo == "Z"))
    zona_a = db.scalar(select(Zona).where(Zona.codigo == "A"))
    r = client.get(M, params={"zona_id": zona_z.id}, headers=headers("admin"))
    assert ids(r) == [2]
    r = client.get(M, params={"zona_id": zona_a.id}, headers=headers("admin"))
    assert ids(r) == [4, 3, 1]


def test_ac_22_filtro_por_rango_de_fechas(client, headers, db, historial):
    ahora = datetime.now(UTC)
    for i, dias in enumerate((10, 5, 2, 0), start=1):
        db.execute(
            Movimiento.__table__.update()
            .where(Movimiento.id == i)
            .values(fecha=ahora - timedelta(days=dias, minutes=1))
        )
    db.commit()
    rango = lambda d, h: ids(
        client.get(
            M,
            params={k: v.isoformat() for k, v in (("desde", d), ("hasta", h)) if v},
            headers=headers("admin"),
        )
    )
    assert rango(ahora - timedelta(days=6), None) == [4, 3, 2]
    assert rango(None, ahora - timedelta(days=3)) == [2, 1]
    assert rango(ahora - timedelta(days=6), ahora - timedelta(days=1)) == [3, 2]
    r = client.get(
        M,
        params={"desde": ahora.isoformat(), "hasta": (ahora - timedelta(days=1)).isoformat()},
        headers=headers("admin"),
    )
    assert r.status_code == 422


def test_ac_22_filtro_invalido_devuelve_422(client, headers, historial):
    assert client.get(M, params={"tipo": "OTRO"}, headers=headers("admin")).status_code == 422
    assert client.get(M, params={"tamano": 500}, headers=headers("admin")).status_code == 422


@pytest.mark.parametrize("rol", ROLES)
def test_ac_73_todos_los_roles_leen_el_historial_y_el_detalle(client, headers, historial, rol):
    assert client.get(M, headers=headers(rol)).status_code == 200
    assert client.get(f"{M}/1", headers=headers(rol)).status_code == 200


def test_historial_sin_token_401_y_detalle_inexistente_404(client, headers):
    assert client.get(M).status_code == 401 and client.get(f"{M}/1").status_code == 401
    r = client.get(f"{M}/999", headers=headers("admin"))
    assert r.status_code == 404 and r.json()["detail"] == "Movimiento 999 no encontrado"


# --- Integración con ubicaciones, inventario y eventos ---


def test_ac_47_detalle_de_nivel_trae_los_5_ultimos_movimientos(client, headers, mundo):
    p, a = mundo.producto, mundo.a
    for _ in range(6):
        crear(client, headers, entrada(p, a, 1))
    d = client.get(f"/api/v1/ubicaciones/niveles/{a.id}", headers=headers("consulta")).json()
    assert [m["id"] for m in d["ultimos_movimientos"]] == [6, 5, 4, 3, 2]
    assert d["ultimos_movimientos"][0]["producto"]["sku"] == "P1"
    assert d["contenido"][0]["cantidad"] == 6


def test_ac_23_el_inventario_es_la_suma_de_los_movimientos(client, headers, db, mundo):
    p, a, b = mundo.producto, mundo.a, mundo.b
    crear(client, headers, entrada(p, a, 10))
    crear(client, headers, traslado(p, a, b, 4))
    crear(client, headers, salida(p, b, 1))
    mov = ajustar(client, headers, 3).json()  # deshace la salida
    assert mov["tipo"] == "AJUSTE"
    for nivel in (a, b):
        entra = db.scalar(
            select(func.coalesce(func.sum(Movimiento.cantidad), 0)).where(
                Movimiento.destino_nivel_id == nivel.id
            )
        )
        sale = db.scalar(
            select(func.coalesce(func.sum(Movimiento.cantidad), 0)).where(
                Movimiento.origen_nivel_id == nivel.id
            )
        )
        assert stock(db, p, nivel) == Decimal(str(entra)) - Decimal(str(sale))


def test_el_registro_publica_un_evento_inventario_tras_confirmar(
    client, headers, mundo, monkeypatch
):
    recibidos: list[tuple[str, dict]] = []
    monkeypatch.setattr(eventos, "_suscriptores", [lambda e, d: recibidos.append((e, d))])
    mov = crear(client, headers, traslado_previo(client, headers, mundo)).json()
    assert recibidos[-1] == (
        "inventario",
        {"niveles": [mundo.a.id, mundo.b.id], "movimiento_id": mov["id"]},
    )


def traslado_previo(client, headers, mundo) -> dict:
    crear(client, headers, entrada(mundo.producto, mundo.a, 10))
    return traslado(mundo.producto, mundo.a, mundo.b, 2)


def test_un_suscriptor_que_falla_no_afecta_al_movimiento(client, headers, mundo, monkeypatch):
    def roto(_e: str, _d: dict) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(eventos, "_suscriptores", [roto])
    assert crear(client, headers, entrada(mundo.producto, mundo.a)).status_code == 201


def test_no_se_borra_un_nivel_con_movimientos(client, headers, mundo):
    crear(client, headers, entrada(mundo.producto, mundo.a))
    r = client.delete(f"/api/v1/ubicaciones/niveles/{mundo.a.id}", headers=headers("admin"))
    assert r.status_code == 409


def test_ajuste_que_devuelve_stock_a_un_producto_inactivo_devuelve_400(client, headers, db, mundo):
    p, a = mundo.producto, mundo.a
    crear(client, headers, entrada(p, a, 5))
    sal = crear(client, headers, salida(p, a, 5)).json()
    p.activo = False
    db.commit()
    antes = n_movs(db)
    r = ajustar(client, headers, sal["id"])
    assert r.status_code == 400 and r.json()["detail"] == f"El producto {p.id} está inactivo"
    assert n_movs(db) == antes and stock(db, p, a) == 0
