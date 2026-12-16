"""GET /almacen/estado: ocupación de todos los niveles activos (RN-11, AC-45, AC-75)."""

from collections.abc import Callable
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.models.nivel import Nivel

URL = "/api/v1/almacen/estado"
ROLES = ("admin", "supervisor", "operario", "consulta")


def por_nivel(cuerpo: dict) -> dict[int, dict]:
    return {n["nivel_id"]: n for n in cuerpo["niveles"]}


@pytest.mark.parametrize("rol", ROLES)
def test_los_cuatro_roles_leen_el_estado(client: TestClient, headers, rol: str) -> None:
    r = client.get(URL, headers=headers(rol))
    assert r.status_code == 200
    assert set(r.json()) == {"generado_en", "layout_version", "niveles"}


def test_sin_token_o_token_invalido_es_401(client: TestClient, headers) -> None:
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers={"Authorization": "Bearer x"}).status_code == 401


def test_nivel_vacio_aparece_en_verde_con_carga_cero(
    client: TestClient, headers, crear_nivel
) -> None:
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=1)
    cuerpo = client.get(URL, headers=headers("consulta")).json()
    assert len(cuerpo["niveles"]) == 1
    n = cuerpo["niveles"][0]
    assert n["nivel_id"] == nivel.id
    assert n["color"] == "verde"
    assert Decimal(str(n["carga_kg"])) == 0
    assert Decimal(str(n["carga_m3"])) == 0
    assert Decimal(str(n["ocupacion_pct"])) == 0


# (kg cargados de 100 kg de capacidad, % esperado, color): bordes de RN-11 y redondeo P-11
BORDES = [
    ("69", "69.0", "verde"),
    ("69.94", "69.9", "verde"),
    ("69.95", "70.0", "amarillo"),  # ROUND_HALF_UP lleva el borde a 70.0
    ("70", "70.0", "amarillo"),
    ("90", "90.0", "amarillo"),
    ("90.04", "90.0", "amarillo"),
    ("90.05", "90.1", "rojo"),
    ("100", "100.0", "rojo"),
]


def test_ac_45_colores_en_los_bordes_de_rn_11(
    client: TestClient, headers, crear_nivel, poner_stock
) -> None:
    esperados: dict[int, tuple[str, str]] = {}
    for i, (kg, pct, color) in enumerate(BORDES, start=1):
        nivel = crear_nivel(capacidad_kg=100, capacidad_m3=10, estante=f"E{i}")
        poner_stock(nivel, kg, peso_kg=1, sku=f"B{i}")
        esperados[nivel.id] = (pct, color)
    niveles = por_nivel(client.get(URL, headers=headers("operario")).json())
    assert set(niveles) == set(esperados)
    for nivel_id, (pct, color) in esperados.items():
        assert Decimal(str(niveles[nivel_id]["ocupacion_pct"])) == Decimal(pct)
        assert niveles[nivel_id]["color"] == color


def test_ocupacion_es_el_maximo_entre_kg_y_m3(
    client: TestClient, headers, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel(capacidad_kg=1000, capacidad_m3=1)
    poner_stock(nivel, 10, peso_kg=1, lado_m="0.5")  # 10 kg = 1 %; 10 x 0.125 m3 = 125 %
    n = por_nivel(client.get(URL, headers=headers("admin")).json())[nivel.id]
    assert Decimal(str(n["ocupacion_pct"])) == Decimal("125.0")
    assert n["color"] == "rojo"


def test_coincide_con_el_detalle_del_nivel(
    client: TestClient, headers, crear_nivel, poner_stock
) -> None:
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=1)
    poner_stock(nivel, 75, peso_kg=1)
    detalle = client.get(f"/api/v1/ubicaciones/niveles/{nivel.id}", headers=headers("admin")).json()
    n = por_nivel(client.get(URL, headers=headers("admin")).json())[nivel.id]
    for campo in ("carga_kg", "carga_m3", "ocupacion_pct", "color"):
        assert n[campo] == detalle[campo]


def test_los_niveles_inactivos_no_salen(
    client: TestClient, headers, db: Session, crear_nivel
) -> None:
    activo = crear_nivel(estante="E1")
    inactivo = crear_nivel(estante="E2")
    db.get(Nivel, inactivo.id).activo = False
    db.commit()
    ids = set(por_nivel(client.get(URL, headers=headers("admin")).json()))
    assert ids == {activo.id}


def test_layout_version_es_null_sin_publicado_y_la_version_publicada_despues(
    client: TestClient, headers, estructura_bd: Session
) -> None:
    antes = client.get(URL, headers=headers("admin")).json()
    assert antes["layout_version"] is None
    assert len(antes["niveles"]) == 54  # todos los activos, vacíos incluidos
    client.post("/api/v1/almacen/layout/propuesta", json={}, headers=headers("admin"))
    publicado = client.post("/api/v1/almacen/layout/borrador/publicar", headers=headers("admin"))
    assert publicado.status_code == 200
    despues = client.get(URL, headers=headers("operario")).json()
    assert despues["layout_version"] == publicado.json()["version"]


def contar_consultas(db: Session, llamada: Callable[[], None]) -> int:
    contador = []
    motor = db.get_bind()

    def _contar(*_: object) -> None:
        contador.append(1)

    event.listen(motor, "before_cursor_execute", _contar)
    try:
        llamada()
    finally:
        event.remove(motor, "before_cursor_execute", _contar)
    return len(contador)


def test_numero_de_consultas_constante(
    client: TestClient, headers, db: Session, crear_nivel, poner_stock
) -> None:
    cabeceras = headers("operario")

    def pedir() -> None:
        assert client.get(URL, headers=cabeceras).status_code == 200

    for i in range(3):
        poner_stock(crear_nivel(estante=f"E{i}"), 5, sku=f"S{i}")
    pocas = contar_consultas(db, pedir)
    for i in range(3, 60):
        nivel = crear_nivel(estante=f"E{i}")
        if i % 2:
            poner_stock(nivel, 5, sku=f"S{i}")
    muchas = contar_consultas(db, pedir)
    assert pocas == muchas
