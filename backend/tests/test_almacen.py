from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.almacen import Almacen

URL = "/api/v1/almacen"
VALIDO = {
    "nombre": "Bodega central",
    "largo_m": 40,
    "ancho_m": 25,
    "alto_m": 8,
    "entrada": {"x": 0, "z": 12},
}


@pytest.fixture
def almacen(db: Session) -> Almacen:
    fila = Almacen(
        id=1,
        nombre="Almacén principal",
        largo_m=40,
        ancho_m=25,
        alto_m=8,
        entrada_x=0,
        entrada_z=12,
    )
    db.add(fila)
    db.commit()
    return fila


@pytest.mark.parametrize("rol", ["admin", "supervisor", "operario", "consulta"])
def test_get_almacen_lo_leen_todos_los_roles(
    client: TestClient, headers, almacen, rol: str
) -> None:
    r = client.get(URL, headers=headers(rol))
    assert r.status_code == 200
    assert r.json() == {
        "nombre": "Almacén principal",
        "largo_m": 40,
        "ancho_m": 25,
        "alto_m": 8,
        "entrada": {"x": 0, "z": 12},
    }


def test_get_almacen_sin_fila_da_404(client: TestClient, headers) -> None:
    r = client.get(URL, headers=headers("admin"))
    assert r.status_code == 404
    assert r.json()["detail"] == "El almacén aún no está configurado"


def test_put_almacen_admin_actualiza_y_persiste(
    client: TestClient, headers, almacen, usuarios, db: Session
) -> None:
    r = client.put(URL, json=VALIDO, headers=headers("admin"))
    assert r.status_code == 200
    assert r.json()["nombre"] == "Bodega central"
    db.expire_all()
    fila = db.get(Almacen, 1)
    assert fila.nombre == "Bodega central"
    assert fila.entrada_z == Decimal(12)
    assert fila.actualizado_por == usuarios["admin"].id
    assert fila.actualizado_en is not None
    assert client.get(URL, headers=headers("consulta")).json()["nombre"] == "Bodega central"


def test_put_almacen_crea_la_fila_si_no_existe(client: TestClient, headers, db: Session) -> None:
    assert client.put(URL, json=VALIDO, headers=headers("admin")).status_code == 200
    assert db.query(Almacen).count() == 1


@pytest.mark.parametrize("entrada", [{"x": 41, "z": 0}, {"x": 0, "z": 25.01}, {"x": -1, "z": 5}])
def test_put_almacen_entrada_fuera_de_limites_da_422(
    client: TestClient, headers, almacen, entrada: dict
) -> None:
    r = client.put(URL, json={**VALIDO, "entrada": entrada}, headers=headers("admin"))
    assert r.status_code == 422
    assert client.get(URL, headers=headers("admin")).json()["largo_m"] == 40


def test_put_almacen_entrada_en_el_borde_es_valida(client: TestClient, headers, almacen) -> None:
    cuerpo = {**VALIDO, "entrada": {"x": 40, "z": 25}}
    assert client.put(URL, json=cuerpo, headers=headers("admin")).status_code == 200


def test_put_almacen_entrada_fuera_de_limites_tiene_mensaje_en_espanol(
    client: TestClient, headers, almacen
) -> None:
    r = client.put(URL, json={**VALIDO, "entrada": {"x": 99, "z": 0}}, headers=headers("admin"))
    assert (
        r.json()["errores"][0]["mensaje"]
        == "La entrada debe estar dentro de los límites del almacén"
    )


@pytest.mark.parametrize(
    "cambio",
    [{"largo_m": 0}, {"ancho_m": -5}, {"alto_m": 0}, {"nombre": "  "}, {"largo_m": 1e8}, {}],
)
def test_put_almacen_valores_invalidos_dan_422(
    client: TestClient, headers, almacen, cambio: dict
) -> None:
    cuerpo = {**VALIDO, **cambio} if cambio else {"nombre": "x"}
    assert client.put(URL, json=cuerpo, headers=headers("admin")).status_code == 422


def test_put_almacen_reducir_el_largo_deja_la_entrada_invalida_da_422(
    client: TestClient, headers, almacen
) -> None:
    cuerpo = {**VALIDO, "largo_m": 10, "entrada": {"x": 20, "z": 0}}
    assert client.put(URL, json=cuerpo, headers=headers("admin")).status_code == 422


@pytest.mark.parametrize("rol", ["supervisor", "operario", "consulta"])
def test_put_almacen_solo_admin_403(client: TestClient, headers, almacen, rol: str) -> None:
    assert client.put(URL, json=VALIDO, headers=headers(rol)).status_code == 403
    assert client.get(URL, headers=headers("admin")).json()["nombre"] == "Almacén principal"


def test_almacen_sin_token_da_401(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
    assert client.put(URL, json=VALIDO).status_code == 401
