"""Servidor MCP (DIR-13, AC-40): 9 herramientas de solo lectura, sin SQL, con datos reales."""

import asyncio
import inspect
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from mcp.client.client import Client
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.producto import Producto
from app.services import asistente_ia, consultas_ia, ruta_service
from mcp_server import db as mcp_db
from mcp_server.server import mcp
from tests.ruta_helpers import estante_manual, layout_manual, pasillo_manual, publicar_layout

HERRAMIENTAS = {
    "buscar_productos",
    "stock_producto",
    "productos_bajo_minimo",
    "ocupacion_almacen",
    "ocupacion_nivel",
    "movimientos_recientes",
    "rotacion_producto",
    "niveles_disponibles",
    "estructura_almacen",
}


async def _llamar_async(nombre: str, argumentos: dict[str, Any]) -> Any:
    async with Client(mcp) as cliente:
        resultado = await cliente.call_tool(nombre, argumentos)
    assert not resultado.is_error, resultado
    return asistente_ia.datos_de_llamada(resultado)


@pytest.fixture
def llamar(mcp_bd: None) -> Callable[..., Any]:
    """llamar("stock_producto", sku="P1"): ejecuta la herramienta por MCP real (en memoria)."""
    return lambda nombre, **argumentos: asyncio.run(_llamar_async(nombre, argumentos))


@pytest.fixture
def filtro(db: Session, crear_nivel, poner_stock) -> tuple[Producto, Nivel]:
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="A", pasillo="1", estante="E3")
    producto = poner_stock(nivel, 12, peso_kg=1, sku="FIL-001")
    producto.nombre = "Filtro de aceite"
    producto.stock_minimo = Decimal(20)
    db.commit()
    return producto, nivel


def _salida(
    db: Session, producto: Producto, nivel: Nivel, usuario_id: int, dias: int = 1, cantidad: int = 1
) -> None:
    db.add(
        Movimiento(
            tipo="SALIDA",
            producto_id=producto.id,
            cantidad=Decimal(cantidad),
            origen_nivel_id=nivel.id,
            usuario_id=usuario_id,
            fecha=datetime.now(UTC) - timedelta(days=dias),
        )
    )
    db.commit()


def test_ac_40_el_conjunto_de_herramientas_es_exactamente_el_de_api_md(mcp_bd):
    async def listar() -> set[str]:
        async with Client(mcp) as cliente:
            return {t.name for t in (await cliente.list_tools()).tools}

    assert asyncio.run(listar()) == HERRAMIENTAS


def test_ac_40_ningun_parametro_acepta_sql_ni_filtros_libres(mcp_bd):
    async def parametros() -> dict[str, set[str]]:
        async with Client(mcp) as cliente:
            return {
                t.name: set(t.input_schema.get("properties", {}))
                for t in (await cliente.list_tools()).tools
            }

    prohibidos = {"sql", "query", "consulta_sql", "consulta", "tabla", "where", "filtro"}
    for nombre, campos in asyncio.run(parametros()).items():
        assert not campos & prohibidos, nombre


def test_ac_40_ningun_servicio_de_consultas_escribe_en_la_bd():
    fuente = inspect.getsource(consultas_ia)
    for prohibido in (".add(", ".delete(", ".commit(", "insert(", "update(", "delete("):
        assert prohibido not in fuente


def test_ac_40_la_sesion_de_lectura_usa_mcp_database_url_o_database_url(monkeypatch):
    from app.core.config import get_settings

    ajustes = get_settings()
    monkeypatch.setattr(ajustes, "mcp_database_url", "")
    assert mcp_db.url_lectura() == ajustes.database_url
    monkeypatch.setattr(ajustes, "mcp_database_url", "postgresql+psycopg://lectura@h/db")
    assert mcp_db.url_lectura() == "postgresql+psycopg://lectura@h/db"


def test_la_sesion_de_lectura_nunca_confirma(db, mcp_bd, filtro):
    with mcp_db.sesion_lectura() as sesion:
        sesion.execute(text("UPDATE productos SET nombre = 'X'"))
    assert db.get(Producto, filtro[0].id).nombre == "Filtro de aceite"


def test_buscar_productos(llamar, filtro):
    r = llamar("buscar_productos", texto="filtro")
    assert r == [
        {
            "id": filtro[0].id,
            "sku": "FIL-001",
            "nombre": "Filtro de aceite",
            "categoria": "General",
            "unidad_medida": "unidad",
            "stock_total": 12,
            "stock_minimo": 20,
        }
    ]
    assert llamar("buscar_productos", texto="FIL-001")[0]["id"] == filtro[0].id


def test_buscar_productos_vacio_y_con_limite(llamar, filtro, poner_stock, crear_nivel):
    assert llamar("buscar_productos", texto="inexistente") == []
    assert llamar("buscar_productos", texto="   ") == []
    nivel = crear_nivel(estante="E9")
    poner_stock(nivel, 1, sku="FIL-002")
    assert len(llamar("buscar_productos", texto="fil", limite=1)) == 1


def test_stock_producto_por_id_y_por_sku(llamar, filtro):
    producto, nivel = filtro
    por_id = llamar("stock_producto", producto_id=producto.id)
    assert por_id == llamar("stock_producto", sku="fil-001")
    assert por_id["producto"] == {"id": producto.id, "sku": "FIL-001", "nombre": "Filtro de aceite"}
    assert por_id["total"] == 12
    assert por_id["ubicaciones"] == [
        {
            "nivel_id": nivel.id,
            "zona": "A",
            "pasillo": "1",
            "estante": "E3",
            "nivel": 1,
            "ruta": "Zona A › Pasillo 1 › Estante E3 › Nivel 1",
            "cantidad": 12,
        }
    ]


def test_stock_producto_inexistente(llamar, filtro):
    assert llamar("stock_producto", producto_id=9999) == {"encontrado": False}
    assert llamar("stock_producto", sku="NO-EXISTE") == {"encontrado": False}


def test_stock_producto_exige_id_o_sku(mcp_bd):
    async def sin_argumentos() -> bool:
        async with Client(mcp) as cliente:
            return (await cliente.call_tool("stock_producto", {})).is_error

    assert asyncio.run(sin_argumentos()) is True


def test_productos_bajo_minimo(llamar, filtro):
    r = llamar("productos_bajo_minimo")
    assert r["factor"] == 2
    assert r["productos"] == [
        {
            "sku": "FIL-001",
            "nombre": "Filtro de aceite",
            "stock_total": 12,
            "stock_minimo": 20,
            "cantidad_sugerida": 28,
        }
    ]


def test_productos_bajo_minimo_vacio(llamar, db, filtro):
    filtro[0].stock_minimo = Decimal(5)
    db.commit()
    assert llamar("productos_bajo_minimo")["productos"] == []


def test_ocupacion_almacen_ordena_por_pct_descendente(llamar, crear_nivel, poner_stock):
    poner_stock(crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="A"), 10, sku="A1")
    poner_stock(crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="B"), 80, sku="B1")
    r = llamar("ocupacion_almacen")
    assert [z["codigo"] for z in r["zonas"]] == ["B", "A"]
    assert r["zonas"][0]["pct"] == 80
    assert r["zonas"][0]["color"] == "amarillo"
    assert r["general"]["pct"] == 45


def test_ocupacion_almacen_sin_datos(llamar):
    r = llamar("ocupacion_almacen")
    assert r["zonas"] == []
    assert r["general"]["pct"] == 0


def test_ocupacion_nivel(llamar, filtro):
    _producto, nivel = filtro
    r = llamar("ocupacion_nivel", nivel_id=nivel.id)
    assert r["ruta"] == "Zona A › Pasillo 1 › Estante E3 › Nivel 1"
    assert (r["capacidad_kg"], r["carga_kg"], r["ocupacion_pct"]) == (100, 12, 12)
    assert r["color"] == "verde"
    assert r["contenido"] == [{"sku": "FIL-001", "nombre": "Filtro de aceite", "cantidad": 12}]


def test_ocupacion_nivel_inexistente(llamar):
    assert llamar("ocupacion_nivel", nivel_id=999) == {"encontrado": False}


def test_movimientos_recientes(llamar, db, filtro, usuarios):
    producto, nivel = filtro
    _salida(db, producto, nivel, usuarios["operario"].id)
    _salida(db, producto, nivel, usuarios["operario"].id, dias=30)
    r = llamar("movimientos_recientes", producto_id=producto.id)
    assert len(r) == 1
    assert r[0]["tipo"] == "SALIDA"
    assert r[0]["sku"] == "FIL-001"
    assert r[0]["origen"] == "Zona A › Pasillo 1 › Estante E3 › Nivel 1"
    assert r[0]["destino"] is None
    assert r[0]["usuario"] == "operario1"
    assert len(llamar("movimientos_recientes", dias=90)) == 2
    assert llamar("movimientos_recientes", tipo="ENTRADA") == []
    assert llamar("movimientos_recientes", nivel_id=nivel.id, tipo="SALIDA")[0]["id"] == r[0]["id"]


def test_movimientos_recientes_rechaza_tipo_fuera_del_enum(mcp_bd):
    async def invalido() -> bool:
        async with Client(mcp) as cliente:
            return (await cliente.call_tool("movimientos_recientes", {"tipo": "BORRAR"})).is_error

    assert asyncio.run(invalido()) is True


def test_rotacion_producto_clases_abc(llamar, db, crear_nivel, poner_stock, usuarios):
    nivel = crear_nivel(capacidad_kg=10000, capacidad_m3=100)
    productos = [poner_stock(nivel, 100, sku=f"R{i}") for i in range(5)]
    for i, producto in enumerate(productos[:4]):  # R0: 4 salidas ... R3: 1; R4 sin historial
        for _ in range(4 - i):
            _salida(db, producto, nivel, usuarios["operario"].id)
    _salida(db, productos[4], nivel, usuarios["operario"].id, dias=45)  # fuera de la ventana
    clases = [llamar("rotacion_producto", producto_id=p.id)["clase"] for p in productos]
    assert clases == ["A", "B", "C", "C", "C"]  # 4 con salidas: 20 % = 0,8 -> 1 A; hasta 2,0 -> 1 B
    r = llamar("rotacion_producto", producto_id=productos[0].id)
    assert r == {
        "producto_id": productos[0].id,
        "ventana_rotacion_dias": 30,
        "salidas_periodo": 4,
        "clase": "A",
    }
    assert llamar("rotacion_producto", producto_id=productos[4].id)["salidas_periodo"] == 0


def test_rotacion_producto_inexistente(llamar):
    assert llamar("rotacion_producto", producto_id=999) == {"encontrado": False}


def test_niveles_disponibles_solo_donde_cabe_toda_la_cantidad(
    llamar, db, crear_nivel, poner_stock, filtro
):
    producto, nivel = filtro  # 12 kg en un nivel de 100 kg
    chico = crear_nivel(capacidad_kg=5, capacidad_m3=1, estante="E4")
    r = llamar("niveles_disponibles", producto_id=producto.id, cantidad=50)
    assert [n["nivel_id"] for n in r] == [nivel.id]
    assert r[0]["capacidad_libre_kg"] == 88
    assert r[0]["ocupacion_resultante_pct"] == 62
    assert r[0]["zona"] == "A"
    assert r[0]["distancia_entrada_m"] is None
    ids = {
        n["nivel_id"] for n in llamar("niveles_disponibles", producto_id=producto.id, cantidad=1)
    }
    assert ids == {nivel.id, chico.id}
    assert llamar("niveles_disponibles", producto_id=producto.id, cantidad=500) == []


def test_niveles_disponibles_con_layout_publicado_da_la_distancia_real_a_la_entrada(
    llamar, db, usuarios, filtro
):
    producto, nivel = filtro
    layout = layout_manual([pasillo_manual(1, 1, 3, 9, 3)], [estante_manual(1, 5, 1.5, [nivel.id])])
    publicar_layout(db, layout, usuarios["admin"].id)
    (r,) = llamar("niveles_disponibles", producto_id=producto.id, cantidad=1)
    esperado = ruta_service.calcular_ruta(db, nivel.id, None).longitud_m
    assert r["distancia_entrada_m"] == esperado == pytest.approx(5.27, abs=0.01)


def test_niveles_disponibles_sin_producto_o_con_cantidad_invalida(llamar, filtro, mcp_bd):
    assert llamar("niveles_disponibles", producto_id=999, cantidad=1) == []

    async def invalida() -> bool:
        async with Client(mcp) as cliente:
            args = {"producto_id": filtro[0].id, "cantidad": 0}
            return (await cliente.call_tool("niveles_disponibles", args)).is_error

    assert asyncio.run(invalida()) is True


def test_niveles_disponibles_ignora_niveles_inactivos(llamar, db, filtro):
    producto, nivel = filtro
    nivel.activo = False
    db.commit()
    assert llamar("niveles_disponibles", producto_id=producto.id, cantidad=1) == []


def test_estructura_almacen(llamar, db, filtro):
    from app.models.almacen import Almacen

    db.add(
        Almacen(id=1, nombre="Central", largo_m=40, ancho_m=20, alto_m=6, entrada_x=0, entrada_z=10)
    )
    db.commit()
    r = llamar("estructura_almacen")
    assert r["almacen"] == {"largo": 40, "ancho": 20, "alto": 6, "entrada": {"x": 0, "z": 10}}
    estante = r["zonas"][0]["pasillos"][0]["estantes"][0]
    assert estante["codigo"] == "E3"
    assert estante["niveles"][0]["nivel_id"] == filtro[1].id
    assert estante["niveles"][0]["capacidad_kg"] == 100


def test_estructura_almacen_vacia(llamar):
    assert llamar("estructura_almacen") == {"almacen": None, "zonas": []}


def test_rotacion_producto_clasifica_por_unidades_no_por_numero_de_movimientos(
    llamar, db, crear_nivel, poner_stock, usuarios
):
    nivel = crear_nivel(capacidad_kg=10000, capacidad_m3=100)
    grande = poner_stock(nivel, 1000, sku="UNO")  # 1 movimiento de 100 unidades
    frecuente = poner_stock(nivel, 1000, sku="CINCO")  # 5 movimientos de 1 unidad
    operario = usuarios["operario"].id
    _salida(db, grande, nivel, operario, cantidad=100)
    for _ in range(5):
        _salida(db, frecuente, nivel, operario)
    r_grande = llamar("rotacion_producto", producto_id=grande.id)
    r_frecuente = llamar("rotacion_producto", producto_id=frecuente.id)
    assert (r_grande["salidas_periodo"], r_grande["clase"]) == (100, "A")
    assert (r_frecuente["salidas_periodo"], r_frecuente["clase"]) == (
        5,
        "C",
    )  # por movimientos sería al revés


def test_productos_bajo_minimo_no_escribe_aunque_falte_la_fila_de_configuracion(llamar, db, filtro):
    from sqlalchemy import event, func, select

    from app.models.configuracion import Configuracion

    db.query(Configuracion).delete()
    db.commit()
    motor = db.get_bind()

    def prohibido(*_: object) -> None:
        raise AssertionError("la sesión del MCP no debe confirmar ni escribir")

    event.listen(motor, "commit", prohibido)
    event.listen(motor, "before_cursor_execute", _sin_escrituras, retval=False)
    try:
        r = llamar("productos_bajo_minimo")
    finally:
        event.remove(motor, "commit", prohibido)
        event.remove(motor, "before_cursor_execute", _sin_escrituras)
    assert r["factor"] == 2  # valor por defecto en memoria
    assert r["productos"][0]["cantidad_sugerida"] == 28
    assert db.scalar(select(func.count()).select_from(Configuracion)) == 0


def _sin_escrituras(_c, _cur, sentencia, *_: object) -> None:
    if sentencia.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
        raise AssertionError(f"escritura desde el MCP: {sentencia[:60]}")


def test_los_parametros_de_texto_tienen_longitud_maxima(mcp_bd):
    async def largo() -> list[bool]:
        async with Client(mcp) as cliente:
            a = await cliente.call_tool("buscar_productos", {"texto": "x" * 101})
            b = await cliente.call_tool("stock_producto", {"sku": "x" * 101})
            return [a.is_error, b.is_error]

    assert asyncio.run(largo()) == [True, True]
