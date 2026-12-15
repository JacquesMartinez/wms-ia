from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.almacen import Almacen
from app.models.configuracion import Configuracion
from app.services import configuracion_service

URL = "/api/v1/configuracion"
VALIDO = {"factor_reposicion": 3, "ancho_min_pasillo_m": 1.2, "ventana_rotacion_dias": 45}
NO_ADMIN = ["supervisor", "operario", "consulta"]


def _mensajes(r) -> list[str]:
    return [e["mensaje"] for e in r.json()["errores"]]


def test_ac_77_valores_por_defecto(client: TestClient, headers) -> None:
    r = client.get(URL, headers=headers("admin"))
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["factor_reposicion"] == 2
    assert cuerpo["ancho_min_pasillo_m"] == 2.5
    assert cuerpo["ventana_rotacion_dias"] == 30
    assert cuerpo["actualizado_por"] is None


def test_ac_77_admin_actualiza_y_persiste_en_la_unica_fila(
    client: TestClient, headers, usuarios, db: Session
) -> None:
    r = client.put(URL, json=VALIDO, headers=headers("admin"))
    assert r.status_code == 200
    assert r.json()["factor_reposicion"] == 3
    assert r.json()["actualizado_por"] == {"id": usuarios["admin"].id, "username": "admin1"}
    assert client.get(URL, headers=headers("admin")).json()["ventana_rotacion_dias"] == 45
    db.expire_all()
    filas = db.query(Configuracion).all()
    assert len(filas) == 1
    assert filas[0].id == 1
    assert filas[0].factor_reposicion == Decimal(3)
    assert filas[0].ancho_min_pasillo_m == Decimal("1.2")
    assert filas[0].actualizado_en is not None


def test_ac_56_admin_fija_el_factor_en_3_y_persiste(
    client: TestClient, headers, db: Session
) -> None:
    cuerpo = {**VALIDO, "factor_reposicion": 3}
    assert client.put(URL, json=cuerpo, headers=headers("admin")).status_code == 200
    assert configuracion_service.obtener_configuracion(db).factor_reposicion == Decimal(3)


@pytest.mark.parametrize("factor", [0.5, 0, -2, 0.99])
def test_ac_56_factor_menor_que_1_da_422_con_mensaje(client: TestClient, headers, factor) -> None:
    r = client.put(URL, json={**VALIDO, "factor_reposicion": factor}, headers=headers("admin"))
    assert r.status_code == 422
    assert _mensajes(r) == ["El factor de reposición debe ser mayor o igual a 1"]


def test_ac_56_factor_exactamente_1_es_valido(client: TestClient, headers) -> None:
    r = client.put(URL, json={**VALIDO, "factor_reposicion": 1}, headers=headers("admin"))
    assert r.status_code == 200


def test_ac_69_valor_por_defecto_y_admin_lo_configura(
    client: TestClient, headers, db: Session
) -> None:
    assert configuracion_service.obtener_configuracion(db).ancho_min_pasillo_m == Decimal("2.5")
    r = client.put(URL, json={**VALIDO, "ancho_min_pasillo_m": 1.2}, headers=headers("admin"))
    assert r.status_code == 200
    assert client.get(URL, headers=headers("admin")).json()["ancho_min_pasillo_m"] == 1.2


@pytest.mark.parametrize("ancho", [0, -1])
def test_ac_69_ancho_minimo_no_positivo_da_422(client: TestClient, headers, ancho) -> None:
    r = client.put(URL, json={**VALIDO, "ancho_min_pasillo_m": ancho}, headers=headers("admin"))
    assert r.status_code == 422
    assert _mensajes(r) == ["El ancho mínimo de pasillo debe ser mayor que cero"]


@pytest.mark.parametrize("dias", [1, 365])
def test_ac_70_ventana_en_los_bordes_es_valida(client: TestClient, headers, dias: int) -> None:
    r = client.put(URL, json={**VALIDO, "ventana_rotacion_dias": dias}, headers=headers("admin"))
    assert r.status_code == 200
    assert r.json()["ventana_rotacion_dias"] == dias


@pytest.mark.parametrize(
    ("campo", "valor", "mensaje"),
    [
        ("factor_reposicion", 0.5, "El factor de reposición debe ser mayor o igual a 1"),
        ("ancho_min_pasillo_m", 0, "El ancho mínimo de pasillo debe ser mayor que cero"),
        ("ventana_rotacion_dias", 0, "La ventana de rotación debe estar entre 1 y 365 días"),
        ("ventana_rotacion_dias", 366, "La ventana de rotación debe estar entre 1 y 365 días"),
    ],
)
def test_ac_77_fuera_de_rango_da_422_y_no_cambia(
    client: TestClient, headers, campo: str, valor, mensaje: str
) -> None:
    r = client.put(URL, json={**VALIDO, campo: valor}, headers=headers("admin"))
    assert r.status_code == 422
    assert _mensajes(r) == [mensaje]
    actual = client.get(URL, headers=headers("admin")).json()
    assert (actual["factor_reposicion"], actual["ancho_min_pasillo_m"]) == (2, 2.5)
    assert actual["ventana_rotacion_dias"] == 30


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"factor_reposicion": 2},  # faltan campos: los tres son obligatorios
        {**VALIDO, "ventana_rotacion_dias": 30.5},
        {**VALIDO, "factor_reposicion": 2.555},
        {**VALIDO, "ancho_min_pasillo_m": 100},
        {**VALIDO, "factor_reposicion": "abc"},
    ],
)
def test_ac_77_cuerpo_incompleto_o_con_precision_invalida_da_422(
    client: TestClient, headers, cuerpo: dict
) -> None:
    assert client.put(URL, json=cuerpo, headers=headers("admin")).status_code == 422


@pytest.mark.parametrize("rol", NO_ADMIN)
def test_ac_77_solo_el_admin_get_y_put_dan_403(
    client: TestClient, headers, rol: str, db: Session
) -> None:
    assert client.get(URL, headers=headers(rol)).status_code == 403
    assert client.put(URL, json=VALIDO, headers=headers(rol)).status_code == 403
    assert db.query(Configuracion).count() == 0 or (
        configuracion_service.obtener_configuracion(db).factor_reposicion == Decimal(2)
    )


@pytest.mark.parametrize("metodo", ["GET", "PUT"])
def test_ac_77_sin_token_da_401(client: TestClient, metodo: str) -> None:
    assert client.request(metodo, URL, json=VALIDO).status_code == 401


def test_ac_77_los_parametros_no_existen_en_almacen_ni_en_configuracion_reposicion(
    client: TestClient, headers
) -> None:
    columnas = set(Almacen.__table__.columns.keys())
    assert not columnas & {"factor_reposicion", "ancho_min_pasillo_m", "ventana_rotacion_dias"}
    assert client.get(URL + "/reposicion", headers=headers("admin")).status_code == 404
    assert client.put(URL + "/reposicion", json={}, headers=headers("admin")).status_code == 404


def test_ac_77_la_bd_impide_otra_fila_y_valores_fuera_de_rango(db: Session) -> None:
    configuracion_service.obtener_configuracion(db)
    for valores in (
        {"id": 2},
        {"id": 1, "factor_reposicion": Decimal("0.5")},
        {"id": 1, "ancho_min_pasillo_m": Decimal(0)},
        {"id": 1, "ventana_rotacion_dias": 366},
    ):
        with pytest.raises(IntegrityError):
            db.execute(insert(Configuracion).values(**valores))
        db.rollback()


def test_servicio_obtener_configuracion_es_reutilizable(client: TestClient, headers, db) -> None:
    """Los reportes (PR 10) leen los parámetros con este servicio, sin pasar por la API."""
    assert configuracion_service.obtener(db) is configuracion_service.obtener_configuracion(db)
    client.put(URL, json=VALIDO, headers=headers("admin"))
    fila = configuracion_service.obtener_configuracion(db)
    assert (fila.factor_reposicion, fila.ventana_rotacion_dias) == (Decimal(3), 45)
