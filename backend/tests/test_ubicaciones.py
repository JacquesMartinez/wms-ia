from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.nivel import Nivel
from app.services.ocupacion_service import color_ocupacion

U = "/api/v1/ubicaciones"
ROLES_SIN_ESCRITURA = ["supervisor", "operario", "consulta"]
TODOS = ["admin", "supervisor", "operario", "consulta"]
NIVEL = {"estante_id": 1, "numero": 1, "alto_m": 1.5, "capacidad_kg": 500, "capacidad_m3": 2.5}

ESCRITURAS = [
    ("POST", "/zonas", {"codigo": "A", "nombre": "Zona A"}),
    ("PATCH", "/zonas/1", {"nombre": "x"}),
    ("DELETE", "/zonas/1", None),
    ("POST", "/pasillos", {"zona_id": 1, "codigo": "1", "ancho_m": 3}),
    ("PATCH", "/pasillos/1", {"ancho_m": 2}),
    ("DELETE", "/pasillos/1", None),
    (
        "POST",
        "/estantes",
        {"pasillo_id": 1, "codigo": "E1", "largo_m": 2, "fondo_m": 1, "alto_m": 3},
    ),
    ("PATCH", "/estantes/1", {"alto_m": 2}),
    ("DELETE", "/estantes/1", None),
    ("POST", "/niveles", NIVEL),
    ("PATCH", "/niveles/1", {"capacidad_kg": 10}),
    ("DELETE", "/niveles/1", None),
]
LECTURAS = ["/arbol", "/zonas", "/pasillos", "/estantes", "/niveles", "/niveles/1"]


@pytest.fixture
def admin_h(headers) -> dict[str, str]:
    return headers("admin")


def _crear_cadena(client: TestClient, h: dict[str, str]) -> dict[str, int]:
    zona = client.post(f"{U}/zonas", json={"codigo": "A", "nombre": "Zona A"}, headers=h).json()
    pasillo = client.post(
        f"{U}/pasillos", json={"zona_id": zona["id"], "codigo": "1", "ancho_m": 3}, headers=h
    ).json()
    estante = client.post(
        f"{U}/estantes",
        json={"pasillo_id": pasillo["id"], "codigo": "E3", "largo_m": 2, "fondo_m": 1, "alto_m": 3},
        headers=h,
    ).json()
    nivel = client.post(
        f"{U}/niveles", json={**NIVEL, "estante_id": estante["id"], "numero": 2}, headers=h
    ).json()
    return {
        "zona": zona["id"],
        "pasillo": pasillo["id"],
        "estante": estante["id"],
        "nivel": nivel["id"],
    }


# --- AC-09 ---
def test_ac_09_admin_define_la_estructura_en_cadena(
    client: TestClient, admin_h, db: Session
) -> None:
    ids = _crear_cadena(client, admin_h)
    niveles = client.get(f"{U}/niveles", headers=admin_h).json()
    assert niveles[0]["ruta"] == "Zona A › Pasillo 1 › Estante E3 › Nivel 2"
    assert niveles[0]["estante_id"] == ids["estante"]
    assert niveles[0]["capacidad_kg"] == 500
    assert (
        client.get(f"{U}/pasillos", params={"zona_id": ids["zona"]}, headers=admin_h).json()[0][
            "zona_id"
        ]
        == ids["zona"]
    )
    assert (
        client.get(f"{U}/estantes", params={"pasillo_id": ids["pasillo"]}, headers=admin_h).json()[
            0
        ]["pasillo_id"]
        == ids["pasillo"]
    )
    assert db.get(Nivel, ids["nivel"]).capacidad_m3 == Decimal("2.5")


@pytest.mark.parametrize(("metodo", "ruta", "cuerpo"), ESCRITURAS)
@pytest.mark.parametrize("rol", ROLES_SIN_ESCRITURA)
def test_ac_09_solo_el_admin_escribe_ubicaciones_403(
    client: TestClient, headers, metodo: str, ruta: str, cuerpo, rol: str
) -> None:
    r = client.request(metodo, U + ruta, json=cuerpo, headers=headers(rol))
    assert r.status_code == 403


@pytest.mark.parametrize(("metodo", "ruta", "cuerpo"), ESCRITURAS)
def test_ac_03_ubicaciones_sin_token_da_401(
    client: TestClient, metodo: str, ruta: str, cuerpo
) -> None:
    assert client.request(metodo, U + ruta, json=cuerpo).status_code == 401


@pytest.mark.parametrize("ruta", LECTURAS)
@pytest.mark.parametrize("rol", TODOS)
def test_ubicaciones_lectura_permitida_a_todos_los_roles(
    client: TestClient, headers, crear_nivel, ruta: str, rol: str
) -> None:
    crear_nivel()
    assert client.get(U + ruta, headers=headers(rol)).status_code == 200


def test_ac_09_pasillo_con_zona_inexistente_da_404(client: TestClient, admin_h) -> None:
    r = client.post(f"{U}/pasillos", json={"zona_id": 999, "codigo": "1"}, headers=admin_h)
    assert r.status_code == 404
    assert r.json()["detail"] == "Zona 999 no encontrada"


def test_ac_09_estante_y_nivel_con_padre_inexistente_dan_404(client: TestClient, admin_h) -> None:
    estante = {"pasillo_id": 999, "codigo": "E1", "largo_m": 2, "fondo_m": 1, "alto_m": 3}
    assert client.post(f"{U}/estantes", json=estante, headers=admin_h).status_code == 404
    assert (
        client.post(f"{U}/niveles", json={**NIVEL, "estante_id": 999}, headers=admin_h).status_code
        == 404
    )


def test_ac_09_patch_y_delete_de_recursos_inexistentes_dan_404(client: TestClient, admin_h) -> None:
    for recurso, cuerpo in [
        ("zonas", {"nombre": "x"}),
        ("pasillos", {"ancho_m": 2}),
        ("estantes", {"alto_m": 2}),
        ("niveles", {"activo": True}),
    ]:
        assert client.patch(f"{U}/{recurso}/99", json=cuerpo, headers=admin_h).status_code == 404
        assert client.delete(f"{U}/{recurso}/99", headers=admin_h).status_code == 404
    assert client.get(f"{U}/niveles/99", headers=admin_h).status_code == 404


def test_codigos_duplicados_dan_409(client: TestClient, admin_h) -> None:
    ids = _crear_cadena(client, admin_h)
    r = client.post(f"{U}/zonas", json={"codigo": "a", "nombre": "otra"}, headers=admin_h)
    assert (r.status_code, r.json()["detail"]) == (409, "Ya existe una zona con el código A")
    r = client.post(
        f"{U}/pasillos", json={"zona_id": ids["zona"], "codigo": "1", "ancho_m": 2}, headers=admin_h
    )
    assert r.status_code == 409
    estante = {
        "pasillo_id": ids["pasillo"],
        "codigo": "E3",
        "largo_m": 1,
        "fondo_m": 1,
        "alto_m": 1,
    }
    assert client.post(f"{U}/estantes", json=estante, headers=admin_h).status_code == 409
    r = client.post(
        f"{U}/niveles", json={**NIVEL, "estante_id": ids["estante"], "numero": 2}, headers=admin_h
    )
    assert (r.status_code, r.json()["detail"]) == (409, "Ya existe el nivel 2 en ese estante")


def test_mismo_codigo_en_otro_padre_es_valido(client: TestClient, admin_h) -> None:
    ids = _crear_cadena(client, admin_h)
    otra = client.post(
        f"{U}/zonas", json={"codigo": "B", "nombre": "Zona B"}, headers=admin_h
    ).json()
    r = client.post(f"{U}/pasillos", json={"zona_id": otra["id"], "codigo": "1"}, headers=admin_h)
    assert r.status_code == 201
    assert r.json()["ancho_m"] == 3  # ancho por defecto
    assert ids["zona"] != otra["id"]


def test_patch_cambia_codigo_a_uno_existente_da_409(client: TestClient, admin_h) -> None:
    _crear_cadena(client, admin_h)
    b = client.post(f"{U}/zonas", json={"codigo": "B", "nombre": "B"}, headers=admin_h).json()
    r = client.patch(f"{U}/zonas/{b['id']}", json={"codigo": "A"}, headers=admin_h)
    assert r.status_code == 409


def test_patch_de_zona_pasillo_y_estante_persiste(client: TestClient, admin_h) -> None:
    ids = _crear_cadena(client, admin_h)
    z = client.patch(
        f"{U}/zonas/{ids['zona']}", json={"nombre": "Nueva", "descripcion": "Alta"}, headers=admin_h
    )
    assert (z.json()["nombre"], z.json()["descripcion"]) == ("Nueva", "Alta")
    z = client.patch(f"{U}/zonas/{ids['zona']}", json={"descripcion": None}, headers=admin_h)
    assert z.json()["descripcion"] is None and z.json()["nombre"] == "Nueva"
    p = client.patch(f"{U}/pasillos/{ids['pasillo']}", json={"ancho_m": 1.2}, headers=admin_h)
    assert p.json()["ancho_m"] == 1.2
    e = client.patch(
        f"{U}/estantes/{ids['estante']}", json={"codigo": "e9", "alto_m": 2.5}, headers=admin_h
    )
    assert (e.json()["codigo"], e.json()["alto_m"]) == ("E9", 2.5)


# --- AC-10 ---
@pytest.mark.parametrize("campo", ["capacidad_kg", "capacidad_m3"])
@pytest.mark.parametrize("valor", [0, -1, -0.5])
def test_ac_10_capacidad_cero_o_negativa_da_422(
    client: TestClient, admin_h, crear_nivel, campo: str, valor: float
) -> None:
    nivel = crear_nivel()
    r = client.post(
        f"{U}/niveles",
        json={**NIVEL, "estante_id": nivel.estante_id, "numero": 5, campo: valor},
        headers=admin_h,
    )
    assert r.status_code == 422
    assert r.json()["errores"][0]["mensaje"] == "La capacidad debe ser mayor que cero"


def test_ac_10_patch_con_capacidad_no_positiva_da_422(
    client: TestClient, admin_h, crear_nivel
) -> None:
    nivel = crear_nivel()
    for cuerpo in ({"capacidad_kg": 0}, {"capacidad_m3": -2}):
        assert (
            client.patch(f"{U}/niveles/{nivel.id}", json=cuerpo, headers=admin_h).status_code == 422
        )


@pytest.mark.parametrize(
    ("ruta", "cuerpo"),
    [
        ("/pasillos", {"zona_id": 1, "codigo": "1", "ancho_m": 0}),
        ("/estantes", {"pasillo_id": 1, "codigo": "E", "largo_m": 0, "fondo_m": 1, "alto_m": 1}),
        ("/niveles", {**NIVEL, "numero": 0}),
        ("/niveles", {**NIVEL, "alto_m": 0}),
        ("/niveles", {**NIVEL, "capacidad_kg": 1e12}),
        ("/zonas", {"codigo": "", "nombre": "x"}),
        ("/zonas", {"codigo": "A" * 11, "nombre": "x"}),
        ("/zonas", {"codigo": "A", "nombre": " "}),
    ],
)
def test_medidas_y_codigos_invalidos_dan_422(
    client: TestClient, admin_h, ruta: str, cuerpo: dict
) -> None:
    assert client.post(U + ruta, json=cuerpo, headers=admin_h).status_code == 422


# --- Borrado ---
def test_borrar_con_hijos_da_409_y_de_hoja_a_raiz_da_204(client: TestClient, admin_h) -> None:
    ids = _crear_cadena(client, admin_h)
    for recurso, clave, texto in [
        ("zonas", "zona", "La zona tiene pasillos; elimínelos primero"),
        ("pasillos", "pasillo", "El pasillo tiene estantes; elimínelos primero"),
        ("estantes", "estante", "El estante tiene niveles; elimínelos primero"),
    ]:
        r = client.delete(f"{U}/{recurso}/{ids[clave]}", headers=admin_h)
        assert (r.status_code, r.json()["detail"]) == (409, texto)
    for recurso, clave in [
        ("niveles", "nivel"),
        ("estantes", "estante"),
        ("pasillos", "pasillo"),
        ("zonas", "zona"),
    ]:
        assert client.delete(f"{U}/{recurso}/{ids[clave]}", headers=admin_h).status_code == 204
    assert client.get(f"{U}/zonas", headers=admin_h).json() == []


def test_borrar_nivel_con_inventario_da_409_y_desactivar_con_stock_tambien(
    client: TestClient, admin_h, crear_nivel, poner_stock, db: Session
) -> None:
    nivel = crear_nivel()
    poner_stock(nivel, 5)
    r = client.delete(f"{U}/niveles/{nivel.id}", headers=admin_h)
    assert (r.status_code, r.json()["detail"]) == (
        409,
        "El nivel tiene movimientos; desactívelo en su lugar",
    )
    r = client.patch(f"{U}/niveles/{nivel.id}", json={"activo": False}, headers=admin_h)
    assert (r.status_code, r.json()["detail"]) == (409, "No se puede desactivar un nivel con stock")
    assert db.get(Nivel, nivel.id).activo is True


def test_desactivar_nivel_vacio_y_reactivarlo(client: TestClient, admin_h, crear_nivel) -> None:
    nivel = crear_nivel()
    r = client.patch(f"{U}/niveles/{nivel.id}", json={"activo": False}, headers=admin_h)
    assert r.status_code == 200 and r.json()["activo"] is False
    r = client.patch(f"{U}/niveles/{nivel.id}", json={"activo": True}, headers=admin_h)
    assert r.json()["activo"] is True


# --- AC-59 ---
def test_ac_59_reducir_capacidad_kg_bajo_la_carga_da_409_y_no_cambia(
    client: TestClient, admin_h, crear_nivel, poner_stock, db: Session
) -> None:
    """No probado con PostgreSQL concurrente: SQLite ignora el FOR UPDATE del nivel."""
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=10)
    poner_stock(nivel, 80)  # 80 kg de carga
    r = client.patch(f"{U}/niveles/{nivel.id}", json={"capacidad_kg": 60}, headers=admin_h)
    assert r.status_code == 409
    cuerpo = r.json()
    assert cuerpo["detail"] == (
        "El cambio dejaría el nivel Zona A › Pasillo 1 › Estante E1 › Nivel 1 "
        "por encima de su capacidad: 80 kg de 60 kg"
    )
    assert cuerpo["niveles_excedidos"] == [nivel.id]
    db.expire_all()
    assert db.get(Nivel, nivel.id).capacidad_kg == Decimal(100)


def test_ac_59_reducir_capacidad_m3_bajo_el_volumen_cargado_da_409(
    client: TestClient, admin_h, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel(capacidad_kg=1000, capacidad_m3=1)
    poner_stock(nivel, 500, lado_m="0.1")  # 500 x 0.001 m3 = 0.5 m3
    r = client.patch(f"{U}/niveles/{nivel.id}", json={"capacidad_m3": 0.4}, headers=admin_h)
    assert r.status_code == 409
    assert r.json()["detail"].endswith("por encima de su capacidad: 0.5 m³ de 0.4 m³")


def test_ac_59_reduccion_compatible_da_200_incluida_la_igual_a_la_carga(
    client: TestClient, admin_h, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=10)
    poner_stock(nivel, 80)
    assert (
        client.patch(
            f"{U}/niveles/{nivel.id}", json={"capacidad_kg": 80}, headers=admin_h
        ).status_code
        == 200
    )
    r = client.patch(
        f"{U}/niveles/{nivel.id}", json={"capacidad_kg": 90, "alto_m": 2}, headers=admin_h
    )
    assert r.status_code == 200 and r.json()["capacidad_kg"] == 90


def test_ac_59_aumentar_capacidad_y_otros_campos_no_valida_la_carga(
    client: TestClient, admin_h, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=10)
    poner_stock(nivel, 80)
    assert (
        client.patch(
            f"{U}/niveles/{nivel.id}", json={"capacidad_kg": 500}, headers=admin_h
        ).status_code
        == 200
    )


# --- RN-11 / árbol ---
@pytest.mark.parametrize(
    ("pct", "color"),
    [
        ("0", "verde"),
        ("69.9", "verde"),
        ("70", "amarillo"),
        ("70.1", "amarillo"),
        ("90", "amarillo"),
        ("90.1", "rojo"),
        ("100", "rojo"),
        ("120", "rojo"),
    ],
)
def test_rn_11_color_en_los_umbrales_exactos(pct: str, color: str) -> None:
    assert color_ocupacion(Decimal(pct)) == color


@pytest.mark.parametrize(
    ("kg", "pct", "color"),
    [(699, 69.9, "verde"), (700, 70, "amarillo"), (900, 90, "amarillo"), (901, 90.1, "rojo")],
)
def test_ac_24_arbol_colorea_por_ocupacion_real_en_los_umbrales(
    client: TestClient, admin_h, crear_nivel, poner_stock, kg: int, pct: float, color: str
) -> None:
    nivel = crear_nivel(capacidad_kg=1000, capacidad_m3=1000)
    poner_stock(nivel, kg)  # 1 kg por unidad
    n = client.get(f"{U}/arbol", headers=admin_h).json()[0]["pasillos"][0]["estantes"][0][
        "niveles"
    ][0]
    assert (n["ocupacion_pct"], n["color"], n["carga_kg"]) == (pct, color, kg)


def test_rn_11_pct_se_redondea_a_un_decimal_antes_de_clasificar(
    client: TestClient, admin_h, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel(capacidad_kg=10000, capacidad_m3=1000)
    poner_stock(nivel, 6996)  # 69,96 % -> 70,0 % amarillo (P-11)
    n = client.get(f"{U}/arbol", headers=admin_h).json()[0]["pasillos"][0]["estantes"][0][
        "niveles"
    ][0]
    assert (n["ocupacion_pct"], n["color"]) == (70, "amarillo")


def test_arbol_la_ocupacion_es_el_maximo_entre_kg_y_m3(
    client: TestClient, admin_h, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel(capacidad_kg=1000, capacidad_m3=1)
    poner_stock(nivel, 100, lado_m="0.2")  # 100 kg (10 %) y 0,8 m3 (80 %)
    n = client.get(f"{U}/arbol", headers=admin_h).json()[0]["pasillos"][0]["estantes"][0][
        "niveles"
    ][0]
    assert (n["ocupacion_pct"], n["color"], n["carga_m3"]) == (80, "amarillo", 0.8)


def test_arbol_suma_varios_productos_y_nivel_vacio_es_verde(
    client: TestClient, admin_h, crear_nivel, poner_stock
) -> None:
    n1 = crear_nivel(capacidad_kg=100, capacidad_m3=100)
    crear_nivel(capacidad_kg=100, capacidad_m3=100, numero=2)
    poner_stock(n1, 30, peso_kg=1, sku="P1")
    poner_stock(n1, 10, peso_kg=2, sku="P2")  # 30 + 20 = 50 kg
    niveles = client.get(f"{U}/arbol", headers=admin_h).json()[0]["pasillos"][0]["estantes"][0][
        "niveles"
    ]
    assert [(n["numero"], n["ocupacion_pct"], n["color"]) for n in niveles] == [
        (1, 50, "verde"),
        (2, 0, "verde"),
    ]


def test_arbol_estructura_jerarquica_y_orden(client: TestClient, admin_h, crear_nivel) -> None:
    crear_nivel(zona="B", pasillo="2", estante="E2", numero=1)
    crear_nivel(zona="A", pasillo="1", estante="E1", numero=2)
    crear_nivel(zona="A", pasillo="1", estante="E1", numero=1)
    arbol = client.get(f"{U}/arbol", headers=admin_h).json()
    assert [z["codigo"] for z in arbol] == ["A", "B"]
    nivel = arbol[0]["pasillos"][0]["estantes"][0]["niveles"]
    assert [n["numero"] for n in nivel] == [1, 2]
    assert nivel[0]["ruta"] == "Zona A › Pasillo 1 › Estante E1 › Nivel 1"
    assert set(arbol[0]["pasillos"][0]) >= {"id", "codigo", "ancho_m", "estantes"}


def test_arbol_vacio_da_lista_vacia(client: TestClient, admin_h) -> None:
    assert client.get(f"{U}/arbol", headers=admin_h).json() == []


def test_detalle_de_nivel_con_contenido_y_ocupacion(
    client: TestClient, admin_h, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=100)
    poner_stock(nivel, 95)
    d = client.get(f"{U}/niveles/{nivel.id}", headers=admin_h).json()
    assert (d["ocupacion_pct"], d["color"], d["carga_kg"]) == (95, "rojo", 95)
    assert d["contenido"][0]["producto"]["sku"] == "P1" and d["contenido"][0]["cantidad"] == 95
    assert d["nivel"]["ruta"] == "Zona A › Pasillo 1 › Estante E1 › Nivel 1"
    assert d["ultimos_movimientos"] == []


def test_inventario_en_cero_no_cuenta_en_la_carga(
    client: TestClient, admin_h, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel()
    poner_stock(nivel, 0)
    n = client.get(f"{U}/arbol", headers=admin_h).json()[0]["pasillos"][0]["estantes"][0][
        "niveles"
    ][0]
    assert n["ocupacion_pct"] == 0
    assert (
        client.patch(f"{U}/niveles/{nivel.id}", json={"activo": False}, headers=admin_h).status_code
        == 200
    )


def test_la_bd_rechaza_capacidad_no_positiva(db: Session, crear_nivel) -> None:
    from sqlalchemy.exc import IntegrityError

    nivel = crear_nivel()
    nivel.capacidad_kg = Decimal(0)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
