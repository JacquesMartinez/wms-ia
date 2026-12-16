import time
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.models.inventario import Inventario
from app.models.producto import Producto
from app.models.zona import Zona

P = "/api/v1/productos"
S = "/api/v1/stock"
TODOS = ["admin", "supervisor", "operario", "consulta"]


def test_ac_29_busqueda_por_sku_o_nombre_sin_distinguir_mayusculas(
    client, headers, crear_nivel, poner_stock, db: Session
):
    poner_stock(crear_nivel(), 5, sku="FIL-001")
    db.query(Producto).filter_by(sku="FIL-001").update({"nombre": "Filtro de Aceite"})
    db.commit()
    h = headers("operario")
    for q in ("fil-00", "FILTRO", "de aceit", "aCeItE"):
        r = client.get(P, params={"q": q}, headers=h).json()
        assert [p["sku"] for p in r["items"]] == ["FIL-001"], q
    assert client.get(P, params={"q": "zzz"}, headers=h).json()["total"] == 0


def test_ac_29_busqueda_trata_comodines_como_texto_literal(
    client, headers, poner_stock, crear_nivel
):
    poner_stock(crear_nivel(), 1, sku="AB-1")
    assert client.get(P, params={"q": "%"}, headers=headers("admin")).json()["total"] == 0
    assert client.get(P, params={"q": "_"}, headers=headers("admin")).json()["total"] == 0


def test_ac_29_buscar_devuelve_zona_pasillo_estante_nivel_y_cantidad(
    client, headers, crear_nivel, poner_stock
):
    n1 = crear_nivel(zona="A", pasillo="1", estante="E3", numero=2)
    n2 = crear_nivel(zona="B", pasillo="2", estante="E1", numero=1)
    poner_stock(n1, 7)
    poner_stock(n2, "3.5", sku="P1")
    r = client.get(f"{S}/buscar", params={"q": "p1"}, headers=headers("operario"))
    assert r.status_code == 200
    (fila,) = r.json()
    assert fila["producto"]["sku"] == "P1" and fila["total"] == 10.5 and fila["sin_stock"] is False
    rutas = {u["ruta"]: u["cantidad"] for u in fila["ubicaciones"]}
    assert rutas == {
        "Zona A › Pasillo 1 › Estante E3 › Nivel 2": 7,
        "Zona B › Pasillo 2 › Estante E1 › Nivel 1": 3.5,
    }
    u = fila["ubicaciones"][0]
    assert (u["zona"], u["pasillo"], u["estante"], u["nivel"]) == ("A", "1", "E3", 2)


def test_ac_29_producto_sin_stock_se_indica_y_no_muestra_ubicaciones(client, headers):
    client.post(
        P,
        json={
            "sku": "VACIO",
            "nombre": "Sin existencias",
            "categoria": "X",
            "largo_m": 1,
            "ancho_m": 1,
            "alto_m": 1,
            "peso_kg": 1,
        },
        headers=headers("admin"),
    )
    (fila,) = client.get(f"{S}/buscar", params={"q": "vacio"}, headers=headers("consulta")).json()
    assert fila["sin_stock"] is True and fila["ubicaciones"] == [] and fila["total"] == 0


def test_ac_29_buscar_exige_minimo_2_caracteres_y_omite_inactivos(
    client, headers, crear_nivel, poner_stock, db: Session
):
    producto = poner_stock(crear_nivel(), 1, sku="INACT")
    assert client.get(f"{S}/buscar", params={"q": "i"}, headers=headers("admin")).status_code == 422
    assert client.get(f"{S}/buscar", headers=headers("admin")).status_code == 422
    producto.activo = False
    db.commit()
    assert client.get(f"{S}/buscar", params={"q": "inact"}, headers=headers("admin")).json() == []


def test_ac_23_stock_por_producto_cantidad_por_nivel_y_total(
    client, headers, crear_nivel, poner_stock
):
    p = poner_stock(crear_nivel(numero=1), 4)
    poner_stock(crear_nivel(numero=2), 6)
    r = client.get(f"{S}/productos/{p.id}", headers=headers("consulta"))
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["total"] == 10 and [u["cantidad"] for u in cuerpo["ubicaciones"]] == [4, 6]
    assert client.get(f"{S}/productos/99", headers=headers("consulta")).status_code == 404


def test_ac_23_stock_ignora_filas_con_cantidad_cero(
    client, headers, crear_nivel, poner_stock, db: Session
):
    nivel = crear_nivel()
    p = poner_stock(nivel, 0)
    cuerpo = client.get(f"{S}/productos/{p.id}", headers=headers("admin")).json()
    assert cuerpo["sin_stock"] is True and cuerpo["ubicaciones"] == []
    assert client.get(S, headers=headers("admin")).json()["total"] == 0


def test_ac_23_listado_de_stock_filtra_por_producto_nivel_y_zona(
    client, headers, crear_nivel, poner_stock, db: Session
):
    na = crear_nivel(zona="A")
    nb = crear_nivel(zona="B")
    p1 = poner_stock(na, 2, sku="P1")
    poner_stock(nb, 3, sku="P2")
    h = headers("operario")
    assert client.get(S, headers=h).json()["total"] == 2
    r = client.get(S, params={"producto_id": p1.id}, headers=h).json()
    assert r["total"] == 1 and r["items"][0]["nivel"]["ruta"].startswith("Zona A")
    assert client.get(S, params={"nivel_id": nb.id}, headers=h).json()["items"][0]["cantidad"] == 3
    zona_a = db.query(Zona).filter_by(codigo="A").one().id
    r = client.get(S, params={"zona_id": zona_a}, headers=h).json()
    assert r["total"] == 1 and r["items"][0]["producto"]["sku"] == "P1"
    assert client.get(S, params={"zona_id": 999}, headers=h).json()["total"] == 0


@pytest.mark.parametrize("rol", TODOS)
def test_ac_79_todos_los_roles_leen_stock_y_busqueda(client, headers, rol):
    for ruta in (S, f"{S}/buscar?q=ab"):
        assert client.get(ruta, headers=headers(rol)).status_code == 200
    assert client.get(S).status_code == 401
    assert client.get(f"{S}/buscar?q=ab").status_code == 401


def test_ac_79_stock_es_solo_lectura_no_hay_escritura(client, headers):
    """El stock solo cambia con movimientos (PR 7): POST /stock no existe para nadie."""
    assert client.post(S, json={}, headers=headers("admin")).status_code == 405


def test_ac_29_busqueda_con_1000_productos_responde_en_menos_de_2_segundos(
    client, headers, crear_nivel, db: Session
):
    nivel = crear_nivel(capacidad_kg=10**8, capacidad_m3=10**6)
    db.add_all(
        Producto(
            sku=f"SKU-{i:05d}",
            nombre=f"Articulo numero {i} de prueba",
            categoria="Carga",
            largo_m=Decimal("0.1"),
            ancho_m=Decimal("0.1"),
            alto_m=Decimal("0.1"),
            peso_kg=Decimal(1),
        )
        for i in range(1000)
    )
    db.flush()
    db.add_all(
        Inventario(producto_id=p.id, nivel_id=nivel.id, cantidad=Decimal(5))
        for p in db.query(Producto).limit(500)
    )
    db.commit()
    h = headers("operario")
    inicio = time.perf_counter()
    r1 = client.get(f"{S}/buscar", params={"q": "numero 49"}, headers=h)
    r2 = client.get(P, params={"q": "sku-0049"}, headers=h)
    assert time.perf_counter() - inicio < 2.0
    assert r1.status_code == 200 and len(r1.json()) == 11  # 49, 490..499
    assert r2.json()["total"] == 10  # sku-0049x


def test_ac_29_buscar_con_espacios_cuenta_el_minimo_tras_el_strip(client, headers):
    h = headers("admin")
    assert client.get(f"{S}/buscar", params={"q": " a "}, headers=h).status_code == 422
    assert client.get(f"{S}/buscar", params={"q": "  ab  "}, headers=h).status_code == 200
