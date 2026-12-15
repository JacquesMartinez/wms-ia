"""Reportes (HU-18..HU-20, HU-38): AC-30..AC-33, AC-56 y AC-73 (reportes)."""

import base64
import contextlib
import csv
import io
import re
import time
import zlib
from decimal import Decimal

import pytest
from openpyxl import load_workbook
from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.producto import Producto

DISP = "/api/v1/reportes/disponibilidad"
REP = "/api/v1/reportes/reposicion"
CFG = "/api/v1/configuracion"
TIEMPO = "x-tiempo-generacion-ms"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TIPOS = {"csv": "text/csv; charset=utf-8", "xlsx": XLSX, "pdf": "application/pdf"}
CONFIG = {"factor_reposicion": 2, "ancho_min_pasillo_m": 2.5, "ventana_rotacion_dias": 30}


def prod(db: Session, sku: str, minimo: str = "0", decimales: bool = False, cat: str = "General"):
    p = Producto(
        sku=sku,
        nombre=f"Prod {sku} ñandú",
        categoria=cat,
        largo_m=Decimal("0.1"),
        ancho_m=Decimal("0.1"),
        alto_m=Decimal("0.1"),
        peso_kg=Decimal(1),
        stock_minimo=Decimal(minimo),
        permite_decimales=decimales,
    )
    db.add(p)
    db.commit()
    return p


def stock(db: Session, p: Producto, nivel, cantidad: str) -> None:
    db.add(Inventario(producto_id=p.id, nivel_id=nivel.id, cantidad=Decimal(cantidad)))
    db.commit()


def pedir(client, headers, ruta, formato="json", rol="supervisor", **params):
    return client.get(ruta, params={"formato": formato, **params}, headers=headers(rol))


@pytest.fixture
def escenario(db, crear_nivel):
    """A: 4 de mínimo 10 (reponer); B: 25 de mínimo 10; C: sin stock, mínimo 0."""
    n1 = crear_nivel(zona="A", estante="E1", numero=1)
    n2 = crear_nivel(zona="B", estante="E2", numero=2)
    a = prod(db, "A-1", "10", cat="Herramientas")
    b = prod(db, "B-1", "10", cat="Ferretería")
    c = prod(db, "C-1")
    stock(db, a, n1, "3")
    stock(db, a, n2, "1")
    stock(db, b, n1, "25")
    return {"n1": n1, "n2": n2, "a": a, "b": b, "c": c}


# --- AC-30: disponibilidad ---


def test_ac_30_disponibilidad_json_con_ruta_completa_y_total(client, headers, escenario):
    r = pedir(client, headers, DISP)
    assert r.status_code == 200
    cuerpo = r.json()
    assert {"generado_en", "filas", "tiempo_generacion_ms"} <= cuerpo.keys()
    filas = {f["sku"]: f for f in cuerpo["filas"]}
    assert set(filas) == {"A-1", "B-1", "C-1"}
    a = filas["A-1"]
    assert a["total"] == 4 and a["categoria"] == "Herramientas" and a["unidad_medida"] == "unidad"
    assert [u["ruta"] for u in a["ubicaciones"]] == [
        "Zona A › Pasillo 1 › Estante E1 › Nivel 1",
        "Zona B › Pasillo 1 › Estante E2 › Nivel 2",
    ]
    assert [u["cantidad"] for u in a["ubicaciones"]] == [3, 1]
    assert filas["C-1"]["total"] == 0 and filas["C-1"]["ubicaciones"] == []


def test_ac_30_filtros_categoria_y_zona(client, headers, escenario):
    por_cat = pedir(client, headers, DISP, categoria="Ferretería").json()["filas"]
    assert [f["sku"] for f in por_cat] == ["B-1"]


def test_ac_30_filtro_zona_solo_cuenta_esa_zona(client, headers, db, escenario):
    from app.models.zona import Zona

    zona_b = db.query(Zona).filter_by(codigo="B").one()
    filas = pedir(client, headers, DISP, zona_id=zona_b.id).json()["filas"]
    assert [(f["sku"], f["total"]) for f in filas] == [("A-1", 1)]
    assert len(filas[0]["ubicaciones"]) == 1


@pytest.mark.parametrize(
    ("rol", "esperado"),
    [("admin", 200), ("supervisor", 200), ("consulta", 200), ("operario", 403)],
)
@pytest.mark.parametrize("ruta", [DISP, REP])
@pytest.mark.parametrize("formato", ["json", "csv"])
def test_ac_30_ac_73_permisos_por_rol(client, headers, ruta, formato, rol, esperado):
    assert pedir(client, headers, ruta, formato, rol=rol).status_code == esperado


@pytest.mark.parametrize("ruta", [DISP, REP])
def test_ac_73_sin_token_es_401(client, ruta):
    assert client.get(ruta).status_code == 401


# --- AC-31 y AC-56: reposición ---


def test_ac_31_reposicion_lista_solo_bajo_minimo(client, headers, escenario):
    cuerpo = pedir(client, headers, REP).json()
    assert cuerpo["factor"] == 2 and cuerpo["mensaje"] is None
    assert cuerpo["filas"] == [
        {
            "sku": "A-1",
            "nombre": "Prod A-1 ñandú",
            "stock_total": 4,
            "stock_minimo": 10,
            "cantidad_sugerida": 16,
        }
    ]


def test_ac_31_nada_que_reponer_indica_mensaje(client, headers, db):
    prod(db, "X-1", "0")
    cuerpo = pedir(client, headers, REP).json()
    assert cuerpo["filas"] == [] and cuerpo["mensaje"] == "No hay productos para reponer"


def test_ac_56_factor_2_y_luego_factor_cambiado_por_admin(client, headers, escenario):
    assert pedir(client, headers, REP).json()["filas"][0]["cantidad_sugerida"] == 16
    r = client.put(CFG, json={**CONFIG, "factor_reposicion": 3}, headers=headers("admin"))
    assert r.status_code == 200
    cuerpo = pedir(client, headers, REP).json()
    assert cuerpo["factor"] == 3 and cuerpo["filas"][0]["cantidad_sugerida"] == 26  # 10x3-4
    client.put(CFG, json={**CONFIG, "factor_reposicion": 1}, headers=headers("admin"))
    assert pedir(client, headers, REP).json()["filas"][0]["cantidad_sugerida"] == 6  # 10-4


def test_ac_56_enteros_redondean_arriba_y_decimales_conservan_3(client, headers, db):
    prod(db, "E-1", "5")  # entero: 5 x 2,5 - 0 = 12,5 -> 13
    prod(db, "D-1", "5", decimales=True)  # decimal: 12,5
    client.put(CFG, json={**CONFIG, "factor_reposicion": 2.5}, headers=headers("admin"))
    filas = {f["sku"]: f["cantidad_sugerida"] for f in pedir(client, headers, REP).json()["filas"]}
    assert filas == {"E-1": 13, "D-1": 12.5}


def test_ac_56_producto_inactivo_no_se_repone(client, headers, db):
    p = prod(db, "I-1", "5")
    p.activo = False
    db.commit()
    assert pedir(client, headers, REP).json()["filas"] == []


# --- AC-32: exportación ---


@pytest.mark.parametrize("ruta", [DISP, REP])
@pytest.mark.parametrize("formato", ["csv", "xlsx", "pdf"])
def test_ac_32_cabeceras_de_archivo(client, headers, escenario, ruta, formato):
    r = pedir(client, headers, ruta, formato, rol="consulta")
    assert r.status_code == 200
    assert r.headers["content-type"] == TIPOS[formato]
    nombre = "disponibilidad" if ruta == DISP else "reposicion"
    disp = r.headers["content-disposition"]
    assert disp.startswith(f'attachment; filename="{nombre}_') and disp.endswith(f'.{formato}"')
    assert len(disp.split("_")[1].split(".")[0]) == 8  # YYYYMMDD


def test_ac_32_csv_disponibilidad_contenido_real(client, headers, escenario):
    r = pedir(client, headers, DISP, "csv")
    assert r.content.startswith(b"\xef\xbb\xbf")
    filas = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert filas[0] == ["SKU", "Nombre", "Categoría", "Unidad", "Ubicaciones", "Total"]
    por_sku = {f[0]: f for f in filas[1:]}
    assert por_sku["A-1"][1] == "Prod A-1 ñandú" and por_sku["A-1"][5] == "4"
    assert "Zona A › Pasillo 1 › Estante E1 › Nivel 1: 3" in por_sku["A-1"][4]
    assert por_sku["C-1"][4] == "" and por_sku["C-1"][5] == "0"


def test_ac_32_csv_reposicion_contenido_real(client, headers, escenario):
    filas = list(csv.reader(io.StringIO(pedir(client, headers, REP, "csv").text.lstrip("\ufeff"))))
    assert filas == [
        ["SKU", "Nombre", "Stock total", "Stock mínimo", "Cantidad sugerida"],
        ["A-1", "Prod A-1 ñandú", "4", "10", "16"],
    ]


def test_ac_32_xlsx_encabezados_tipos_numericos_y_anchos(client, headers, escenario):
    ws = load_workbook(io.BytesIO(pedir(client, headers, REP, "xlsx").content)).active
    assert [c.value for c in ws[1]] == [
        "SKU",
        "Nombre",
        "Stock total",
        "Stock mínimo",
        "Cantidad sugerida",
    ]
    assert [c.value for c in ws[2]] == ["A-1", "Prod A-1 ñandú", 4, 10, 16]
    assert all(isinstance(c.value, (int, float)) for c in ws[2][2:])
    assert ws.column_dimensions["B"].width > 10 and ws.max_row == 2
    wd = load_workbook(io.BytesIO(pedir(client, headers, DISP, "xlsx").content)).active
    assert wd.max_row == 4 and wd["F2"].value == 4 and isinstance(wd["F2"].value, (int, float))


def _texto_pdf(contenido: bytes) -> str:
    """Texto de los streams del PDF (reportlab: ASCII85 + Flate)."""
    texto = ""
    for m in re.finditer(rb"stream\s+(.*?)endstream", contenido, re.DOTALL):
        with contextlib.suppress(ValueError, zlib.error):
            texto += zlib.decompress(base64.a85decode(m.group(1).strip(), adobe=True)).decode(
                "latin-1"
            )
    return texto


@pytest.mark.parametrize("ruta", [DISP, REP])
def test_ac_32_pdf_valido_con_texto_y_fecha(client, headers, escenario, ruta):
    c = pedir(client, headers, ruta, "pdf").content
    assert c.startswith(b"%PDF") and b"%%EOF" in c[-20:]
    texto = _texto_pdf(c)
    assert "Reporte de" in texto and "Generado el" in texto and "A-1" in texto


def test_ac_32_pdf_pagina_tablas_largas(client, headers, db):
    for i in range(300):
        prod(db, f"L-{i:03}", "5")
    c = pedir(client, headers, REP, "pdf").content
    assert c.count(b"/Type /Page\n") + c.count(b"/Type /Page ") >= 3


def test_ac_32_reposicion_sin_filas_exporta_mensaje(client, headers, db):
    prod(db, "X-1")
    ws = load_workbook(io.BytesIO(pedir(client, headers, REP, "xlsx").content)).active
    assert ws["A2"].value == "No hay productos para reponer"
    assert "No hay productos para reponer" in _texto_pdf(pedir(client, headers, REP, "pdf").content)


@pytest.mark.parametrize("ruta", [DISP, REP])
def test_ac_32_formato_no_soportado_es_422(client, headers, ruta):
    r = pedir(client, headers, ruta, "docx")
    assert r.status_code == 422
    cuerpo = r.json()
    assert cuerpo["detail"] == "Datos inválidos" and cuerpo["errores"][0]["campo"] == "formato"


# --- AC-33: tiempo de generación ---


@pytest.mark.parametrize("ruta", [DISP, REP])
@pytest.mark.parametrize("formato", ["json", "csv", "xlsx", "pdf"])
def test_ac_33_cabecera_de_tiempo_en_todos_los_formatos(client, headers, escenario, ruta, formato):
    r = pedir(client, headers, ruta, formato)
    assert int(r.headers[TIEMPO]) >= 0
    if formato == "json":
        assert r.json()["tiempo_generacion_ms"] == int(r.headers[TIEMPO])


def test_ac_33_5000_productos_y_50000_movimientos_en_menos_de_60_s(
    client, headers, db, crear_nivel, usuarios
):
    nivel = crear_nivel(capacidad_kg=10**9, capacidad_m3=10**9)
    db.execute(
        insert(Producto),
        [
            {
                "sku": f"S-{i:05}",
                "nombre": f"Producto {i}",
                "categoria": f"Cat {i % 20}",
                "unidad_medida": "unidad",
                "largo_m": 0.1,
                "ancho_m": 0.1,
                "alto_m": 0.1,
                "peso_kg": 1,
                "stock_minimo": 10 if i % 2 else 0,
                "permite_decimales": False,
                "activo": True,
            }
            for i in range(5000)
        ],
    )
    ids = [p for (p,) in db.query(Producto.id).all()]
    db.execute(
        insert(Inventario),
        [{"producto_id": p, "nivel_id": nivel.id, "cantidad": i % 7} for i, p in enumerate(ids)],
    )
    db.execute(
        insert(Movimiento),
        [
            {
                "tipo": "ENTRADA",
                "producto_id": ids[i % 5000],
                "cantidad": 1,
                "destino_nivel_id": nivel.id,
                "usuario_id": usuarios["admin"].id,
            }
            for i in range(50000)
        ],
    )
    db.commit()
    t0 = time.perf_counter()
    for ruta in (DISP, REP):
        for formato in ("json", "csv", "xlsx", "pdf"):
            r = pedir(client, headers, ruta, formato)
            assert r.status_code == 200 and int(r.headers[TIEMPO]) < 60_000
    assert time.perf_counter() - t0 < 60


# --- Inyección de fórmulas (CSV / Excel) ---

PELIGROSOS = ['=HYPERLINK("http://x","y")', "+1", "-2", "@SUM(1)"]


@pytest.fixture
def productos_peligrosos(db):
    for i, nombre in enumerate(PELIGROSOS):
        p = prod(db, f"=SKU{i}", "10", cat="@cat")
        p.nombre = nombre
    db.commit()


@pytest.mark.parametrize("ruta", [DISP, REP])
def test_inyeccion_csv_texto_peligroso_lleva_apostrofo_y_numeros_no(
    client, headers, productos_peligrosos, ruta
):
    filas = list(csv.reader(io.StringIO(pedir(client, headers, ruta, "csv").text.lstrip("\ufeff"))))
    assert {f[1] for f in filas[1:]} == {"'" + n for n in PELIGROSOS}
    assert all(f[0].startswith("'=SKU") for f in filas[1:])
    if ruta == REP:
        assert all(f[2] == "0" and f[4] == "20" for f in filas[1:])  # números sin apóstrofo


@pytest.mark.parametrize("ruta", [DISP, REP])
def test_inyeccion_xlsx_ninguna_celda_es_formula(client, headers, productos_peligrosos, ruta):
    ws = load_workbook(io.BytesIO(pedir(client, headers, ruta, "xlsx").content)).active
    celdas = [c for fila in ws.iter_rows(min_row=2) for c in fila]
    assert all(c.data_type != "f" for c in celdas)
    assert {c.value for c in celdas if c.column == 2} == {"'" + n for n in PELIGROSOS}
    if ruta == REP:
        assert all(isinstance(c.value, (int, float)) for c in celdas if c.column >= 3)


def test_inyeccion_pdf_muestra_el_texto_escapado(client, headers, productos_peligrosos):
    c = pedir(client, headers, REP, "pdf").content
    assert c.startswith(b"%PDF")
    texto = _texto_pdf(c)
    assert "@SUM" in texto and "HYPERLINK" in texto  # texto visible, sin interpretarse
