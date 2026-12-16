"""GET /almacen/buscar: dónde está un producto, para resaltarlo en el 3D (AC-44, AC-74)."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.inventario import Inventario
from app.models.producto import Producto
from tests.ruta_helpers import pasillo_central, publicar_layout

URL = "/api/v1/almacen/buscar"
ROLES = ("admin", "supervisor", "operario", "consulta")


@pytest.fixture
def con_filtro(crear_nivel, poner_stock, db: Session):
    """FIL-001 'Filtro de aceite' con 7 en el nivel 1 y 3,5 en el nivel 2 (estantes E1 y E2)."""
    n1 = crear_nivel(zona="A", pasillo="1", estante="E1", numero=2)
    n2 = crear_nivel(zona="A", pasillo="1", estante="E2", numero=1)
    poner_stock(n1, 7, sku="FIL-001", lado_m="0.1")
    poner_stock(n2, "3.5", sku="FIL-001")
    db.query(Producto).filter_by(sku="FIL-001").update(
        {"nombre": "Filtro de aceite", "permite_decimales": True}
    )
    db.commit()
    return n1, n2


@pytest.mark.parametrize("rol", ROLES)
def test_ac_44_los_cuatro_roles_buscan(client: TestClient, headers, con_filtro, rol: str) -> None:
    n1, n2 = con_filtro
    r = client.get(URL, params={"q": "fil-00"}, headers=headers(rol))
    assert r.status_code == 200
    (fila,) = r.json()
    assert (fila["producto"]["sku"], fila["producto"]["nombre"]) == ("FIL-001", "Filtro de aceite")
    assert set(fila["producto"]) == {"id", "sku", "nombre"}
    assert [(n["nivel_id"], n["cantidad"]) for n in fila["niveles"]] == [(n1.id, 7), (n2.id, 3.5)]
    assert fila["niveles"][0]["ruta"] == "Zona A › Pasillo 1 › Estante E1 › Nivel 2"
    assert {n["estante_id"] for n in fila["niveles"]} == {n1.estante_id, n2.estante_id}
    assert set(fila["niveles"][0]) == {"nivel_id", "estante_id", "ruta", "cantidad", "en_layout"}


def test_busca_por_nombre_sin_distinguir_mayusculas(
    client: TestClient, headers, con_filtro
) -> None:
    for q in ("ACEITE", "de aceit", "  filtro  "):
        r = client.get(URL, params={"q": q}, headers=headers("operario"))
        assert [f["producto"]["sku"] for f in r.json()] == ["FIL-001"], q


def test_sin_token_es_401(client: TestClient) -> None:
    assert client.get(URL, params={"q": "fil"}).status_code == 401
    assert (
        client.get(URL, params={"q": "fil"}, headers={"Authorization": "Bearer x"}).status_code
        == 401
    )


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "   "}, {"q": "a"}])
def test_q_ausente_o_demasiado_corta_es_422(client: TestClient, headers, params) -> None:
    r = client.get(URL, params=params, headers=headers("admin"))
    assert r.status_code == 422


def test_ac_44_producto_sin_stock_no_aparece(
    client: TestClient, headers, db: Session, con_filtro, crear_nivel
) -> None:
    sin_stock = Producto(
        sku="BUJ-001",
        nombre="Bujía",
        categoria="General",
        largo_m=Decimal("0.1"),
        ancho_m=Decimal("0.1"),
        alto_m=Decimal("0.1"),
        peso_kg=Decimal(1),
    )
    db.add(sin_stock)
    db.flush()
    db.add(Inventario(producto_id=sin_stock.id, nivel_id=crear_nivel(estante="E9").id, cantidad=0))
    db.commit()
    for q in ("BUJ", "bujía", "zzz-no-existe"):
        r = client.get(URL, params={"q": q}, headers=headers("consulta"))
        assert (r.status_code, r.json()) == (200, []), q


def test_producto_inactivo_no_aparece(client: TestClient, headers, db: Session, con_filtro) -> None:
    db.query(Producto).filter_by(sku="FIL-001").update({"activo": False})
    db.commit()
    assert client.get(URL, params={"q": "FIL"}, headers=headers("admin")).json() == []


def test_los_productos_sin_stock_no_ocupan_el_limite(
    client: TestClient, headers, db: Session, crear_nivel, poner_stock
) -> None:
    for i in range(25):  # 25 SKU sin existencias que ordenan antes
        db.add(
            Producto(
                sku=f"A-{i:02d}",
                nombre="Tornillo",
                categoria="General",
                largo_m=Decimal("0.1"),
                ancho_m=Decimal("0.1"),
                alto_m=Decimal("0.1"),
                peso_kg=Decimal(1),
            )
        )
    db.commit()
    poner_stock(crear_nivel(), 4, sku="Z-99")
    db.query(Producto).filter_by(sku="Z-99").update({"nombre": "Tornillo largo"})
    db.commit()
    r = client.get(URL, params={"q": "tornillo"}, headers=headers("operario"))
    assert [f["producto"]["sku"] for f in r.json()] == ["Z-99"]


def test_sin_layout_publicado_igual_dice_donde_esta_y_en_layout_es_false(
    client: TestClient, headers, con_filtro
) -> None:
    """La búsqueda responde dónde hay stock; el aviso de 'sin modelo 3D' lo da /almacen/ruta."""
    (fila,) = client.get(URL, params={"q": "FIL"}, headers=headers("operario")).json()
    assert [n["en_layout"] for n in fila["niveles"]] == [False, False]
    ruta = client.get(
        "/api/v1/almacen/ruta", params={"nivel_id": fila["niveles"][0]["nivel_id"]},
        headers=headers("operario"),
    ).json()  # fmt: skip
    assert ruta["motivo"] == "sin_layout"


def test_con_layout_marca_los_niveles_que_el_layout_no_dibuja(
    client: TestClient, headers, db: Session, usuarios, con_filtro, crear_nivel, poner_stock
) -> None:
    n1, n2 = con_filtro
    publicar_layout(db, pasillo_central(), usuarios["admin"].id)  # dibuja los niveles 1 y 2
    nuevo = crear_nivel(estante="E7")  # posterior al layout
    poner_stock(nuevo, 2, sku="FIL-001")
    (fila,) = client.get(URL, params={"q": "FIL"}, headers=headers("operario")).json()
    en_layout = {n["nivel_id"]: n["en_layout"] for n in fila["niveles"]}
    assert en_layout == {n1.id: True, n2.id: True, nuevo.id: False}
