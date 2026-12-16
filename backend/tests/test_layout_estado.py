"""Sincronización del layout publicado con la estructura actual (AC-55, AC-71, P-17, P-22)."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.estante import Estante
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.zona import Zona

URL = "/api/v1/almacen/layout"
MSG = "Layout desactualizado: genera uno nuevo"
MSG_SIN = (
    "Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta."
)


@pytest.fixture
def publicado(client: TestClient, headers, estructura_bd: Session) -> Session:
    client.post(f"{URL}/propuesta", json={}, headers=headers("admin"))
    assert client.post(f"{URL}/borrador/publicar", headers=headers("admin")).status_code == 200
    return estructura_bd


def sincronizar(client: TestClient, headers) -> dict:
    r = client.get(f"{URL}/sincronizacion", headers=headers("admin"))
    assert r.status_code == 200
    return r.json()


def test_ac_55_sin_publicado_responde_el_mismo_aviso_que_get_layout(
    client: TestClient, headers, estructura_bd
) -> None:
    assert sincronizar(client, headers) == {
        "publicado": False,
        "desactualizado": True,
        "niveles_faltantes": [],
        "niveles_sobrantes": [],
        "estructura_cambiada": False,
        "mensaje": MSG_SIN,
    }


def test_ac_55_recien_publicado_esta_al_dia(client: TestClient, headers, publicado) -> None:
    assert sincronizar(client, headers) == {
        "publicado": True,
        "desactualizado": False,
        "niveles_faltantes": [],
        "niveles_sobrantes": [],
        "estructura_cambiada": False,
        "mensaje": None,
    }


def test_ac_71_cambiar_la_capacidad_de_un_nivel_desactualiza(
    client: TestClient, headers, publicado: Session
) -> None:
    nivel = publicado.get(Nivel, 1)
    original = nivel.capacidad_kg
    nivel.capacidad_kg = Decimal(1300)
    publicado.commit()
    r = sincronizar(client, headers)
    assert (r["desactualizado"], r["estructura_cambiada"], r["mensaje"]) == (True, True, MSG)
    assert (r["niveles_faltantes"], r["niveles_sobrantes"]) == ([], [])
    nivel.capacidad_kg = original
    publicado.commit()
    assert sincronizar(client, headers)["desactualizado"] is False


@pytest.mark.parametrize(
    ("modelo", "campo", "valor"),
    [
        (Estante, "largo_m", Decimal("4.0")),
        (Estante, "fondo_m", Decimal("1.2")),
        (Estante, "alto_m", Decimal("3.5")),
        (Pasillo, "ancho_m", Decimal("3.5")),
        (Nivel, "alto_m", Decimal("1.2")),
        (Nivel, "capacidad_m3", Decimal(9)),
        (Zona, "codigo", "Q"),
    ],
)
def test_ac_71_cambiar_las_medidas_de_la_estructura_desactualiza(
    client: TestClient, headers, publicado: Session, modelo, campo, valor
) -> None:
    setattr(publicado.get(modelo, 1), campo, valor)
    publicado.commit()
    r = sincronizar(client, headers)
    assert (r["desactualizado"], r["estructura_cambiada"], r["mensaje"]) == (True, True, MSG)


def test_ac_71_nivel_nuevo_es_faltante_y_nivel_desactivado_es_sobrante(
    client: TestClient, headers, publicado: Session, crear_nivel
) -> None:
    nuevo = crear_nivel(zona="D", pasillo="P1", estante="E1", numero=1)
    r = sincronizar(client, headers)
    assert (r["niveles_faltantes"], r["niveles_sobrantes"]) == ([nuevo.id], [])
    assert r["desactualizado"] is True and r["mensaje"] == MSG
    publicado.delete(publicado.get(Nivel, nuevo.id))
    publicado.commit()
    publicado.get(Nivel, 5).activo = False
    publicado.commit()
    r = sincronizar(client, headers)
    assert (r["niveles_faltantes"], r["niveles_sobrantes"]) == ([], [5])
    assert r["desactualizado"] is True


def test_ac_71_ni_el_inventario_ni_la_configuracion_desactualizan(
    client: TestClient, headers, publicado: Session, poner_stock
) -> None:
    poner_stock(publicado.get(Nivel, 1), 5)
    r = client.put(
        "/api/v1/configuracion",
        json={"factor_reposicion": "3", "ancho_min_pasillo_m": "4", "ventana_rotacion_dias": 10},
        headers=headers("admin"),
    )
    assert r.status_code == 200
    assert sincronizar(client, headers)["desactualizado"] is False


def test_ac_55_cambiar_la_configuracion_no_modifica_el_layout_guardado(
    client: TestClient, headers, estructura_bd: Session
) -> None:
    """P-22: el umbral de pasillo se lee al validar; lo ya guardado no se recalcula."""
    client.post(f"{URL}/propuesta", json={}, headers=headers("admin"))
    client.put(
        "/api/v1/configuracion",
        json={"factor_reposicion": "2", "ancho_min_pasillo_m": "5", "ventana_rotacion_dias": 30},
        headers=headers("admin"),
    )
    assert client.get(f"{URL}/borrador", headers=headers("admin")).json()["advertencias"] == []
    layout = client.get(f"{URL}/borrador", headers=headers("admin")).json()["layout"]
    r = client.put(f"{URL}/borrador", json={"layout": layout}, headers=headers("admin"))
    assert {a["codigo"] for a in r.json()["advertencias"]} == {"PASILLO_ANGOSTO"}
    assert r.json()["valido"] is True


def test_ac_55_el_hash_de_la_propuesta_es_el_de_la_estructura_actual(
    client: TestClient, headers, estructura_bd: Session
) -> None:
    from app.models.modelo3d import Modelo3D
    from app.services import consultas_ia
    from app.services.layout_validacion import calcular_estructura_hash

    client.post(f"{URL}/propuesta", json={}, headers=headers("admin"))
    fila = estructura_bd.scalars(select(Modelo3D)).one()
    assert fila.estructura_hash == calcular_estructura_hash(
        consultas_ia.estructura_almacen(estructura_bd)
    )
