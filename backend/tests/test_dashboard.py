"""Dashboard y alertas (HU-15..HU-17): AC-24..AC-28, RN-06, RN-11 (P-11) y evento alerta_stock."""

import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import eventos
from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.producto import Producto
from app.services import dashboard_service

D = "/api/v1/dashboard"
ALERTAS = "/api/v1/alertas/stock-minimo"
M = "/api/v1/movimientos"
ROLES = ["admin", "supervisor", "operario", "consulta"]


def producto(db: Session, sku: str = "P1", minimo: str = "0", peso: str = "1") -> Producto:
    p = Producto(
        sku=sku,
        nombre=f"Producto {sku}",
        categoria="General",
        largo_m=Decimal("0.1"),
        ancho_m=Decimal("0.1"),
        alto_m=Decimal("0.1"),
        peso_kg=Decimal(peso),
        stock_minimo=Decimal(minimo),
    )
    db.add(p)
    db.commit()
    return p


def mover(client, headers, tipo: str, p: Producto, nivel, cantidad: int, rol: str = "operario"):
    campo = "destino_nivel_id" if tipo == "ENTRADA" else "origen_nivel_id"
    cuerpo = {"tipo": tipo, "producto_id": p.id, "cantidad": cantidad, campo: nivel.id}
    return client.post(M, json=cuerpo, headers=headers(rol))


def get(client, headers, ruta: str = D, rol: str = "consulta"):
    r = client.get(ruta, headers=headers(rol))
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def eventos_capturados():
    recibidos: list[tuple[str, dict]] = []

    def suscriptor(evento: str, datos: dict) -> None:
        recibidos.append((evento, datos))

    eventos._suscriptores.append(suscriptor)
    yield recibidos
    eventos._suscriptores.remove(suscriptor)  # solo el propio: el bus SSE también está suscrito


# --- AC-24: ocupación general y por zona ---


def test_ac_24_ocupacion_general_y_por_zona(client, headers, db, crear_nivel, poner_stock):
    a1 = crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="A", estante="E1", numero=1)
    a2 = crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="A", estante="E1", numero=2)
    b1 = crear_nivel(capacidad_kg=200, capacidad_m3=1, zona="B", estante="E1", numero=1)
    poner_stock(a1, 50, peso_kg=1)  # 50 kg de 100; m3 0,05 de 1
    poner_stock(b1, 190, peso_kg=1)  # 190 de 200 kg = 95 %
    d = get(client, headers)
    g = d["ocupacion_general"]
    assert (g["carga_kg"], g["capacidad_kg"]) == (240, 400)
    assert g["pct_kg"] == 60.0 and g["pct"] == 60.0 and g["color"] == "verde"
    por_zona = {z["zona"]["codigo"]: z for z in d["ocupacion_por_zona"]}
    assert set(por_zona) == {"A", "B"}
    assert por_zona["A"]["pct"] == 25.0 and por_zona["A"]["color"] == "verde"
    assert por_zona["B"]["pct"] == 95.0 and por_zona["B"]["color"] == "rojo"
    assert por_zona["B"]["zona"].keys() == {"id", "codigo", "nombre"}
    assert a2.id and "capacidad_m3" in g and "pct_m3" in g


def test_ac_24_pct_es_el_maximo_de_kg_y_m3(client, headers, crear_nivel, poner_stock):
    n = crear_nivel(capacidad_kg=1000, capacidad_m3="0.01")
    poner_stock(n, 5, peso_kg=1, lado_m="0.1")  # 0,5 % kg, 0,005 m3 de 0,01 = 50 % m3
    o = get(client, headers)["ocupacion_general"]
    assert (o["pct_kg"], o["pct_m3"], o["pct"]) == (0.5, 50.0, 50.0)


@pytest.mark.parametrize(
    ("carga", "pct", "color"),
    [
        (69.96, 70.0, "amarillo"),  # P-11: se clasifica sobre el valor redondeado
        (69.94, 69.9, "verde"),
        (90.04, 90.0, "amarillo"),
        (90.05, 90.1, "rojo"),
    ],
)
def test_ac_24_umbrales_y_redondeo_p11(
    client, headers, crear_nivel, poner_stock, carga, pct, color
):
    n = crear_nivel(capacidad_kg=10000, capacidad_m3=100)
    poner_stock(n, round(carga * 100), peso_kg="1")  # carga/10000*100 = carga %
    o = get(client, headers)["ocupacion_general"]
    assert (o["pct"], o["color"]) == (pct, color)


def test_ac_24_zona_sin_niveles_y_almacen_vacio(client, headers, db, crear_nivel):
    from app.models.zona import Zona

    db.add(Zona(codigo="Z", nombre="Vacía"))
    db.commit()
    d = get(client, headers)
    assert d["ocupacion_general"]["pct"] == 0 and d["ocupacion_general"]["color"] == "verde"
    assert d["ocupacion_por_zona"][0]["capacidad_kg"] == 0
    assert d["bajo_minimo"] == [] and d["movimientos_recientes"] == []
    assert d["movimientos_hoy"] == 0


def test_ac_24_niveles_inactivos_no_cuentan(client, headers, db, crear_nivel, poner_stock):
    n1 = crear_nivel(capacidad_kg=100, numero=1)
    n2 = crear_nivel(capacidad_kg=100, numero=2)
    poner_stock(n1, 50)
    n2.activo = False
    db.commit()
    o = get(client, headers)["ocupacion_general"]
    assert (o["capacidad_kg"], o["pct_kg"]) == (100, 50.0)


# --- AC-25 / AC-26 / AC-27: bajo mínimo y recientes ---


def test_ac_25_lista_solo_productos_bajo_minimo(client, headers, db, crear_nivel, poner_stock):
    n = crear_nivel()
    poner_stock(n, 4, sku="BAJO")
    poner_stock(n, 20, sku="OK")
    db.query(Producto).filter_by(sku="BAJO").one().stock_minimo = Decimal(10)
    db.query(Producto).filter_by(sku="OK").one().stock_minimo = Decimal(10)
    producto(db, "SIN", minimo="0")  # mínimo 0: nunca hay alerta
    producto(db, "CERO", minimo="5")  # sin stock: stock 0 < 5
    db.commit()
    d = get(client, headers)
    assert [a["producto"]["sku"] for a in d["bajo_minimo"]] == [
        "BAJO",
        "CERO",
    ]  # mayor faltante primero
    alerta = d["bajo_minimo"][0]
    assert alerta["stock_total"] == 4 and alerta["stock_minimo"] == 10 and alerta["faltante"] == 6
    assert alerta["producto"].keys() == {"id", "sku", "nombre"}
    assert get(client, headers, ALERTAS) == d["bajo_minimo"]


def test_ac_25_producto_inactivo_no_alerta(client, headers, db):
    p = producto(db, minimo="5")
    p.activo = False
    db.commit()
    assert get(client, headers, ALERTAS) == []


def test_ac_25_diez_movimientos_recientes_ordenados(client, headers, db, crear_nivel, usuarios):
    n = crear_nivel()
    p = producto(db)
    ahora = datetime.now(UTC)
    for i in range(12):
        db.add(
            Movimiento(
                tipo="ENTRADA",
                producto_id=p.id,
                cantidad=Decimal(1),
                destino_nivel_id=n.id,
                usuario_id=usuarios["operario"].id,
                fecha=ahora - timedelta(minutes=12 - i),
            )
        )
    db.commit()
    d = get(client, headers)
    rec = d["movimientos_recientes"]
    assert len(rec) == 10
    fechas = [m["fecha"] for m in rec]
    assert fechas == sorted(fechas, reverse=True)
    assert rec[0]["destino"]["ruta"] and rec[0]["usuario"]["username"] == "operario1"
    assert d["movimientos_hoy"] >= 10


def test_ac_26_alerta_bajo_minimo(
    client, headers, db, crear_nivel, poner_stock, eventos_capturados
):
    n = crear_nivel()
    p = poner_stock(n, 12)
    p.stock_minimo = Decimal(10)
    db.commit()
    assert get(client, headers)["bajo_minimo"] == []
    assert mover(client, headers, "SALIDA", p, n, 3).status_code == 201  # 12 -> 9
    bajo = get(client, headers)["bajo_minimo"]
    assert [(a["producto"]["sku"], a["stock_total"], a["faltante"]) for a in bajo] == [("P1", 9, 1)]
    # No hay productos bajo el mínimo sin alerta (todo el catálogo)
    reales = {
        pid
        for pid, total, minimo in db.query(
            Producto.id, func.coalesce(func.sum(Inventario.cantidad), 0), Producto.stock_minimo
        )
        .outerjoin(Inventario, Inventario.producto_id == Producto.id)
        .group_by(Producto.id)
        if total < minimo
    }
    assert {a["producto"]["id"] for a in bajo} == reales
    assert ("alerta_stock", {"producto_id": p.id, "bajo_minimo": True}) in eventos_capturados


def test_ac_26_salida_que_no_cruza_no_publica_alerta(
    client, headers, db, crear_nivel, poner_stock, eventos_capturados
):
    n = crear_nivel()
    p = poner_stock(n, 30)
    p.stock_minimo = Decimal(10)
    db.commit()
    mover(client, headers, "SALIDA", p, n, 5)
    assert [e for e, _ in eventos_capturados] == ["inventario"]


def test_ac_27_entrada_repone_y_la_alerta_desaparece(
    client, headers, db, crear_nivel, poner_stock, eventos_capturados
):
    n = crear_nivel()
    p = poner_stock(n, 9)
    p.stock_minimo = Decimal(10)
    db.commit()
    assert len(get(client, headers)["bajo_minimo"]) == 1
    assert mover(client, headers, "ENTRADA", p, n, 1).status_code == 201  # 9 -> 10 (= mínimo)
    assert get(client, headers)["bajo_minimo"] == []
    assert get(client, headers, ALERTAS) == []
    assert ("alerta_stock", {"producto_id": p.id, "bajo_minimo": False}) in eventos_capturados


def test_ac_27_la_correccion_tambien_publica_el_cruce(
    client, headers, db, crear_nivel, poner_stock, eventos_capturados
):
    n = crear_nivel()
    p = poner_stock(n, 12)
    p.stock_minimo = Decimal(10)
    db.commit()
    mov = mover(client, headers, "SALIDA", p, n, 3).json()
    r = client.post(
        f"{M}/{mov['id']}/corregir", json={"motivo": "prueba"}, headers=headers("supervisor")
    )
    assert r.status_code == 201
    assert get(client, headers)["bajo_minimo"] == []
    avisos = [d["bajo_minimo"] for e, d in eventos_capturados if e == "alerta_stock"]
    assert avisos == [True, False]


def test_movimiento_rechazado_no_publica_alerta(
    client, headers, db, crear_nivel, poner_stock, eventos_capturados
):
    n = crear_nivel()
    p = poner_stock(n, 5)
    assert mover(client, headers, "SALIDA", p, n, 50).status_code == 400
    assert eventos_capturados == []


# --- AC-28: roles y autenticación ---


@pytest.mark.parametrize("rol", ROLES)
def test_ac_28_los_cuatro_roles_ven_dashboard_y_alertas(client, headers, rol):
    for ruta in (D, ALERTAS):
        assert client.get(ruta, headers=headers(rol)).status_code == 200


@pytest.mark.parametrize("ruta", [D, ALERTAS])
def test_ac_28_sin_token_401(client, ruta):
    assert client.get(ruta).status_code == 401


def test_contrato_json_del_dashboard(client, headers):
    d = get(client, headers)
    assert set(d) == {
        "ocupacion_general",
        "ocupacion_por_zona",
        "bajo_minimo",
        "movimientos_recientes",
        "movimientos_hoy",
        "generado_en",
    }
    assert set(d["ocupacion_general"]) == {
        "carga_kg", "capacidad_kg", "pct_kg", "carga_m3", "capacidad_m3", "pct_m3", "pct", "color"
    }  # fmt: skip
    assert d["generado_en"].endswith(("Z", "+00:00"))


# --- Eficiencia ---


def test_consultas_constantes_y_tiempo_razonable(client, headers, db, crear_nivel, usuarios):
    """Sin N+1: las consultas no crecen con el número de niveles, productos o movimientos."""
    from sqlalchemy import event

    n = crear_nivel()
    ahora = datetime.now(UTC)

    def poblar(desde: int, hasta: int) -> None:
        for i in range(desde, hasta):
            p = producto(db, f"S{i}", minimo="5")
            db.add(Inventario(producto_id=p.id, nivel_id=n.id, cantidad=Decimal(1)))
            db.add(
                Movimiento(
                    tipo="ENTRADA",
                    producto_id=p.id,
                    cantidad=Decimal(1),
                    destino_nivel_id=n.id,
                    usuario_id=usuarios["operario"].id,
                    fecha=ahora,
                )
            )
        db.commit()

    def contar() -> int:
        cuenta: list[int] = []

        def contador(*_: object) -> None:
            cuenta.append(1)

        engine = db.get_bind()
        event.listen(engine, "before_cursor_execute", contador)
        try:
            get(client, headers)
        finally:
            event.remove(engine, "before_cursor_execute", contador)
        return len(cuenta)

    poblar(0, 5)
    pocas = contar()
    poblar(5, 300)
    inicio = time.perf_counter()
    muchas = contar()
    assert muchas == pocas
    assert time.perf_counter() - inicio < 2


# --- movimientos_hoy en la zona horaria del almacén ---


def test_movimientos_hoy_corta_el_dia_en_hora_de_panama(db, crear_nivel, usuarios):
    """23:30 locales de ayer (04:30 UTC) no cuentan; 00:30 locales de hoy (05:30 UTC) sí."""
    n = crear_nivel()
    p = producto(db)
    for hora_utc in (4, 5):
        db.add(
            Movimiento(
                tipo="ENTRADA",
                producto_id=p.id,
                cantidad=Decimal(1),
                destino_nivel_id=n.id,
                usuario_id=usuarios["operario"].id,
                fecha=datetime(2026, 6, 10, hora_utc, 30, tzinfo=UTC),
            )
        )
    db.commit()
    ahora = datetime(2026, 6, 10, 6, 0, tzinfo=UTC)  # 01:00 del 10 de junio en Panamá
    assert dashboard_service.dashboard(db, ahora=ahora).movimientos_hoy == 1
    # El mismo instante visto desde UTC contaría ambos: la zona es la que manda.
    assert dashboard_service.inicio_del_dia(ahora, "America/Panama") == datetime(
        2026, 6, 10, 5, 0, tzinfo=UTC
    )
    assert dashboard_service.inicio_del_dia(ahora, "UTC") == datetime(2026, 6, 10, tzinfo=UTC)


# --- alerta_stock: productos inactivos y cambios de stock_minimo ---


def test_alerta_stock_al_cambiar_stock_minimo_en_ambos_sentidos(
    client, headers, db, crear_nivel, poner_stock, eventos_capturados
):
    n = crear_nivel()
    p = poner_stock(n, 12)
    p.stock_minimo = Decimal(10)
    db.commit()
    url = f"/api/v1/productos/{p.id}"
    assert client.patch(url, json={"stock_minimo": 20}, headers=headers("admin")).status_code == 200
    assert [x["producto"]["sku"] for x in get(client, headers)["bajo_minimo"]] == ["P1"]
    assert client.patch(url, json={"stock_minimo": 5}, headers=headers("admin")).status_code == 200
    assert get(client, headers)["bajo_minimo"] == []
    avisos = [d["bajo_minimo"] for e, d in eventos_capturados if e == "alerta_stock"]
    assert avisos == [True, False]


def test_alerta_stock_no_se_publica_si_el_estado_no_cambia(
    client, headers, db, crear_nivel, poner_stock, eventos_capturados
):
    n = crear_nivel()
    p = poner_stock(n, 12)
    p.stock_minimo = Decimal(10)
    db.commit()
    r = client.patch(
        f"/api/v1/productos/{p.id}", json={"stock_minimo": 11}, headers=headers("admin")
    )
    assert r.status_code == 200 and eventos_capturados == []


def test_alerta_stock_no_se_publica_para_productos_inactivos(
    client, headers, db, crear_nivel, poner_stock, eventos_capturados
):
    n = crear_nivel()
    p = poner_stock(n, 12)
    p.stock_minimo = Decimal(10)
    p.activo = False  # inactivo con stock (dato heredado): sin alertas ni eventos
    db.commit()
    assert (
        mover(client, headers, "SALIDA", p, n, 5).status_code == 404
    )  # un producto inactivo no admite movimientos
    p.activo = True
    db.commit()
    mover(client, headers, "SALIDA", p, n, 5)  # 12 -> 7: cruza
    p.activo = False
    db.commit()
    eventos_capturados.clear()
    mov = db.query(Movimiento).one()
    r = client.post(
        f"{M}/{mov.id}/corregir", json={"motivo": "prueba"}, headers=headers("supervisor")
    )
    assert r.status_code == 400  # el ajuste devolvería stock a un producto inactivo
    assert get(client, headers, ALERTAS) == [] and eventos_capturados == []


def test_en_alerta_es_falso_para_producto_inactivo(db, crear_nivel, poner_stock):
    from app.services import movimiento_service

    p = poner_stock(crear_nivel(), 2)
    p.stock_minimo = Decimal(10)
    db.commit()
    assert movimiento_service.en_alerta(db, p) is True
    p.activo = False
    assert movimiento_service.en_alerta(db, p) is False
