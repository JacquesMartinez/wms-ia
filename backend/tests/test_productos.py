from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.cantidades import validar_cantidad
from app.models.inventario import Inventario
from app.models.producto import Producto

P = "/api/v1/productos"
NUEVO = {
    "sku": "fil-001",
    "nombre": "Filtro de aceite",
    "categoria": "Repuestos",
    "unidad_medida": "unidad",
    "largo_m": 0.2,
    "ancho_m": 0.1,
    "alto_m": 0.1,
    "peso_kg": 0.5,
    "stock_minimo": 5,
}
TODOS = ["admin", "supervisor", "operario", "consulta"]

ESCRITURAS = [
    ("POST", P, NUEVO),
    ("PATCH", f"{P}/1", {"stock_minimo": 3}),
    ("DELETE", f"{P}/1", None),
]


def _crear(client: TestClient, h: dict[str, str], **extra: object) -> dict:
    r = client.post(P, json={**NUEVO, **extra}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_ac_07_supervisor_crea_producto_y_queda_consultable_por_sku(client, headers):
    creado = _crear(client, headers("supervisor"))
    assert creado["sku"] == "FIL-001"  # se guarda en mayúsculas (AC-08)
    assert creado["permite_decimales"] is False  # P-09: false si no se envía
    assert creado["volumen_m3"] == pytest.approx(0.002)
    assert creado["stock_total"] == 0 and creado["bajo_minimo"] is True
    r = client.get(f"{P}/sku/fil-001", headers=headers("consulta"))
    assert r.status_code == 200 and r.json()["id"] == creado["id"]
    assert client.get(f"{P}/{creado['id']}", headers=headers("operario")).status_code == 200


def test_detalle_y_sku_inexistente_devuelven_404(client, headers):
    assert client.get(f"{P}/99", headers=headers("admin")).status_code == 404
    r = client.get(f"{P}/sku/NOEXISTE", headers=headers("admin"))
    assert r.status_code == 404 and "NOEXISTE" in r.json()["detail"]


def test_ac_08_sku_duplicado_devuelve_409(client, headers):
    _crear(client, headers("admin"))
    r = client.post(P, json={**NUEVO, "sku": "FIL-001"}, headers=headers("admin"))
    assert r.status_code == 409
    assert r.json()["detail"] == "Ya existe un producto con el SKU FIL-001"


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("peso_kg", 0),
        ("peso_kg", -1),
        ("largo_m", 0),
        ("ancho_m", -0.5),
        ("alto_m", 0),
        ("stock_minimo", -1),
        ("sku", "  "),
        ("nombre", ""),
    ],
)
def test_ac_08_datos_invalidos_devuelven_422(client, headers, campo, valor):
    r = client.post(P, json={**NUEVO, campo: valor}, headers=headers("admin"))
    assert r.status_code == 422
    assert r.json()["errores"][0]["campo"] == campo


def test_ac_08_campo_obligatorio_faltante_devuelve_422(client, headers):
    datos = {k: v for k, v in NUEVO.items() if k != "peso_kg"}
    r = client.post(P, json=datos, headers=headers("admin"))
    assert r.status_code == 422 and r.json()["errores"][0]["mensaje"] == "Este campo es obligatorio"


def test_ac_57_stock_minimo_con_decimales_en_producto_entero_devuelve_422(client, headers):
    r = client.post(P, json={**NUEVO, "stock_minimo": 2.5}, headers=headers("admin"))
    assert r.status_code == 422
    assert r.json()["errores"][0]["mensaje"] == "Este producto solo admite cantidades enteras"


def test_ac_58_producto_con_decimales_admite_stock_minimo_fraccionario(client, headers):
    creado = _crear(client, headers("admin"), permite_decimales=True, stock_minimo=2.5)
    assert creado["stock_minimo"] == 2.5 and creado["permite_decimales"] is True
    r = client.post(P, json={**NUEVO, "sku": "X", "stock_minimo": 1.0005}, headers=headers("admin"))
    assert r.status_code == 422  # máximo 3 decimales


def test_ac_57_validar_cantidad_reutilizable_para_movimientos():
    from fastapi import HTTPException

    validar_cantidad(False, Decimal(3))
    validar_cantidad(False, Decimal("3.000"))
    validar_cantidad(True, Decimal("2.5"))
    with pytest.raises(HTTPException) as e1:
        validar_cantidad(False, Decimal("2.5"))
    assert e1.value.status_code == 422
    assert e1.value.detail == "Este producto solo admite cantidades enteras"
    with pytest.raises(HTTPException) as e2:
        validar_cantidad(True, Decimal("1.2345"))
    assert e2.value.status_code == 422


def test_ac_11_supervisor_actualiza_stock_minimo_y_persiste(client, headers, db: Session):
    creado = _crear(client, headers("admin"))
    r = client.patch(
        f"{P}/{creado['id']}", json={"stock_minimo": 12}, headers=headers("supervisor")
    )
    assert r.status_code == 200 and r.json()["stock_minimo"] == 12
    db.expire_all()
    assert db.get(Producto, creado["id"]).stock_minimo == Decimal(12)
    assert db.get(Producto, creado["id"]).actualizado_en is not None


def test_ac_11_patch_stock_minimo_negativo_o_decimal_en_entero_devuelve_422(client, headers):
    creado = _crear(client, headers("admin"))
    url = f"{P}/{creado['id']}"
    assert client.patch(url, json={"stock_minimo": -1}, headers=headers("admin")).status_code == 422
    r = client.patch(url, json={"stock_minimo": 1.5}, headers=headers("admin"))
    assert (
        r.status_code == 422
        and r.json()["detail"] == "Este producto solo admite cantidades enteras"
    )


def test_patch_producto_inexistente_devuelve_404(client, headers):
    assert client.patch(f"{P}/9", json={"nombre": "x"}, headers=headers("admin")).status_code == 404


@pytest.mark.parametrize("rol", ["operario", "consulta"])
def test_ac_11_operario_y_consulta_no_gestionan_productos_403(client, headers, rol):
    assert client.post(P, json=NUEVO, headers=headers(rol)).status_code == 403


@pytest.mark.parametrize("metodo,ruta,cuerpo", ESCRITURAS)
@pytest.mark.parametrize("rol,esperado", [("operario", 403), ("consulta", 403)])
def test_ac_04_escrituras_sin_permiso_devuelven_403(
    client, headers, metodo, ruta, cuerpo, rol, esperado
):
    assert client.request(metodo, ruta, json=cuerpo, headers=headers(rol)).status_code == esperado


@pytest.mark.parametrize("metodo,ruta,cuerpo", ESCRITURAS)
def test_ac_03_escrituras_sin_token_devuelven_401(client, metodo, ruta, cuerpo):
    assert client.request(metodo, ruta, json=cuerpo).status_code == 401


@pytest.mark.parametrize("rol", TODOS)
def test_ac_79_todos_los_roles_leen_productos_200(client, headers, rol):
    _crear(client, headers("admin"))
    assert client.get(P, headers=headers(rol)).status_code == 200
    assert client.get(f"{P}/sku/FIL-001", headers=headers(rol)).status_code == 200
    assert client.get(P).status_code == 401


def test_listado_pagina_y_filtra_por_categoria_y_activo(client, headers):
    h = headers("admin")
    for i in range(3):
        _crear(client, h, sku=f"A-{i}", categoria="Aceites")
    _crear(client, h, sku="B-1", categoria="Filtros")
    r = client.get(P, params={"tamano": 2, "pagina": 2}, headers=h).json()
    assert r["total"] == 4 and len(r["items"]) == 2 and r["pagina"] == 2
    assert client.get(P, params={"categoria": "aceites"}, headers=h).json()["total"] == 3
    assert client.get(P, params={"activo": "false"}, headers=h).json()["total"] == 0
    assert client.get(P, params={"tamano": 201}, headers=h).status_code == 422


def test_ac_60_cambio_de_peso_que_excede_nivel_devuelve_409_y_no_cambia(
    client, headers, crear_nivel, poner_stock, db: Session
):
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=10)
    producto = poner_stock(nivel, 8, peso_kg=10, sku="PES")  # 80 kg de 100
    r = client.patch(f"{P}/{producto.id}", json={"peso_kg": 15}, headers=headers("supervisor"))
    assert r.status_code == 409
    cuerpo = r.json()
    assert cuerpo["niveles_excedidos"] == [nivel.id]
    assert "Zona A › Pasillo 1 › Estante E1 › Nivel 1" in cuerpo["detail"]
    assert "120 kg de 100 kg" in cuerpo["detail"]
    db.expire_all()
    assert db.get(Producto, producto.id).peso_kg == Decimal(10)


def test_ac_60_cambio_de_medidas_que_excede_volumen_devuelve_409(
    client, headers, crear_nivel, poner_stock
):
    nivel = crear_nivel(capacidad_kg=1000, capacidad_m3=1)
    producto = poner_stock(nivel, 100, lado_m="0.2")  # 100 * 0.008 = 0.8 m3 de 1
    r = client.patch(f"{P}/{producto.id}", json={"alto_m": 0.3}, headers=headers("admin"))
    assert r.status_code == 409 and r.json()["niveles_excedidos"] == [nivel.id]
    assert "m³" in r.json()["detail"]


def test_ac_60_cambio_compatible_devuelve_200(client, headers, crear_nivel, poner_stock):
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=10)
    producto = poner_stock(nivel, 8, peso_kg=10, sku="PES")
    r = client.patch(f"{P}/{producto.id}", json={"peso_kg": 12}, headers=headers("supervisor"))
    assert r.status_code == 200 and r.json()["peso_kg"] == 12  # 96 kg de 100


def test_ac_60_producto_sin_stock_cambia_peso_sin_validar_niveles(client, headers):
    creado = _crear(client, headers("admin"))
    r = client.patch(f"{P}/{creado['id']}", json={"peso_kg": 9999}, headers=headers("admin"))
    assert r.status_code == 200


def test_pasar_a_enteros_con_stock_fraccionario_devuelve_409(
    client, headers, crear_nivel, db: Session
):
    nivel = crear_nivel()
    creado = _crear(client, headers("admin"), permite_decimales=True)
    db.add(Inventario(producto_id=creado["id"], nivel_id=nivel.id, cantidad=Decimal("2.5")))
    db.commit()
    r = client.patch(
        f"{P}/{creado['id']}", json={"permite_decimales": False}, headers=headers("admin")
    )
    assert r.status_code == 409


def test_desactivar_producto_sin_stock_es_baja_logica_204(client, headers, db: Session):
    creado = _crear(client, headers("supervisor"))
    assert client.delete(f"{P}/{creado['id']}", headers=headers("supervisor")).status_code == 204
    db.expire_all()
    assert db.get(Producto, creado["id"]).activo is False
    assert client.get(P, params={"activo": "true"}, headers=headers("admin")).json()["total"] == 0


def test_desactivar_producto_con_stock_devuelve_409(client, headers, crear_nivel, poner_stock):
    producto = poner_stock(crear_nivel(), 5, sku="CON")
    r = client.delete(f"{P}/{producto.id}", headers=headers("admin"))
    assert (
        r.status_code == 409
        and r.json()["detail"] == "No se puede desactivar un producto con stock"
    )
    r = client.patch(f"{P}/{producto.id}", json={"activo": False}, headers=headers("admin"))
    assert r.status_code == 409


def test_desactivar_producto_inexistente_devuelve_404(client, headers):
    assert client.delete(f"{P}/9", headers=headers("admin")).status_code == 404


def test_bajo_minimo_rn_06_y_filtro(client, headers, crear_nivel, poner_stock, db: Session):
    producto = poner_stock(crear_nivel(), 5, sku="BAJO")
    producto.stock_minimo = Decimal(10)
    db.commit()
    _crear(client, headers("admin"), sku="OK", stock_minimo=0)
    fila = client.get(f"{P}/{producto.id}", headers=headers("consulta")).json()
    assert fila["stock_total"] == 5 and fila["bajo_minimo"] is True
    bajos = client.get(P, params={"bajo_minimo": "true"}, headers=headers("admin")).json()
    assert [p["sku"] for p in bajos["items"]] == ["BAJO"]
    ok = client.get(P, params={"bajo_minimo": "false"}, headers=headers("admin")).json()
    assert [p["sku"] for p in ok["items"]] == ["OK"]


def test_ac_60_reducir_peso_en_nivel_ya_sobrecargado_devuelve_200(
    client, headers, crear_nivel, poner_stock, db: Session
):
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=10)
    producto = poner_stock(nivel, 8, peso_kg=10, sku="SOBRE")  # 80 kg
    nivel.capacidad_kg = Decimal(50)  # el nivel quedó sobrecargado por fuera del flujo
    db.commit()
    r = client.patch(f"{P}/{producto.id}", json={"peso_kg": 9}, headers=headers("admin"))
    assert r.status_code == 200 and r.json()["peso_kg"] == 9
    r = client.patch(f"{P}/{producto.id}", json={"peso_kg": 9.5}, headers=headers("admin"))
    assert r.status_code == 409  # aumentar sigue validándose


def test_ac_57_stock_minimo_con_ceros_decimales_cuenta_como_entero(client, headers):
    creado = _crear(client, headers("admin"), sku="ENT", stock_minimo="2.000")
    assert creado["stock_minimo"] == 2
    r = client.patch(f"{P}/{creado['id']}", json={"stock_minimo": 10.0}, headers=headers("admin"))
    assert r.status_code == 200 and r.json()["stock_minimo"] == 10
    r = client.post(
        P, json={**NUEVO, "sku": "FR", "stock_minimo": "1.500"}, headers=headers("admin")
    )
    assert r.status_code == 422


def test_sku_se_recorta_antes_de_validar_longitud(client, headers):
    creado = _crear(client, headers("admin"), sku="  ab-1  ")
    assert creado["sku"] == "AB-1"
    r = client.post(P, json={**NUEVO, "sku": " " * 5}, headers=headers("admin"))
    assert r.status_code == 422 and r.json()["errores"][0]["campo"] == "sku"


def test_categorias_en_uso_sin_repetir_y_ordenadas(client, headers):
    h = headers("supervisor")
    for sku, categoria in (("A-1", "Motor"), ("A-2", "filtros"), ("A-3", "Motor")):
        _crear(client, h, sku=sku, categoria=categoria)
    inactivo = _crear(client, h, sku="A-4", categoria="Retail")
    assert client.delete(f"{P}/{inactivo['id']}", headers=h).status_code == 204
    for rol in TODOS:
        r = client.get(f"{P}/categorias", headers=headers(rol))
        assert r.status_code == 200
        assert r.json() == ["filtros", "Motor", "Retail"]


def test_categorias_exige_sesion(client):
    assert client.get(f"{P}/categorias").status_code == 401
