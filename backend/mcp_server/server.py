"""Herramientas MCP de solo lectura (api.md, "Herramientas MCP"; AC-40).

Parámetros tipados: ninguna herramienta acepta SQL, nombres de tabla ni filtros libres. La lógica
vive en `app/services/consultas_ia.py`; aquí solo se abre la sesión de solo lectura.
"""

from decimal import Decimal
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from app.services import consultas_ia as q
from mcp_server.db import sesion_lectura

mcp = MCPServer(
    "wms-mcp",
    instructions="Consultas de solo lectura del inventario del almacén. No modifican datos.",
)

TipoMovimiento = Literal["ENTRADA", "SALIDA", "TRASLADO", "AJUSTE"]
Texto = Annotated[str, Field(max_length=100)]


@mcp.tool()
def buscar_productos(texto: Texto, limite: int = 10) -> list[dict[str, Any]]:
    """Busca productos activos por SKU o parte del nombre; devuelve stock total y mínimo."""
    with sesion_lectura() as db:
        return q.buscar_productos(db, texto, limite)


@mcp.tool()
def stock_producto(producto_id: int | None = None, sku: Texto | None = None) -> dict[str, Any]:
    """Cantidad total y ubicaciones exactas (con nivel_id) de un producto, por id o SKU."""
    with sesion_lectura() as db:
        return q.stock_producto(db, producto_id, sku)


@mcp.tool()
def productos_bajo_minimo(limite: int = 50) -> dict[str, Any]:
    """Productos con stock total menor al mínimo y la cantidad sugerida a reponer."""
    with sesion_lectura() as db:
        return q.productos_bajo_minimo(db, limite)


@mcp.tool()
def ocupacion_almacen() -> dict[str, Any]:
    """Ocupación general y por zona, la zona más llena primero."""
    with sesion_lectura() as db:
        return q.ocupacion_almacen(db)


@mcp.tool()
def ocupacion_nivel(nivel_id: int) -> dict[str, Any]:
    """Capacidad, carga, porcentaje de ocupación, color y contenido de un nivel."""
    with sesion_lectura() as db:
        return q.ocupacion_nivel(db, nivel_id)


@mcp.tool()
def movimientos_recientes(
    producto_id: int | None = None,
    nivel_id: int | None = None,
    tipo: TipoMovimiento | None = None,
    dias: int = 7,
    limite: int = 20,
) -> list[dict[str, Any]]:
    """Movimientos de los últimos `dias` (máx. 90), del más nuevo al más antiguo."""
    with sesion_lectura() as db:
        return q.movimientos_recientes(db, producto_id, nivel_id, tipo, dias, limite)


@mcp.tool()
def rotacion_producto(producto_id: int) -> dict[str, Any]:
    """Clase de rotación ABC del producto según sus salidas en la ventana configurada."""
    with sesion_lectura() as db:
        return q.rotacion_producto(db, producto_id)


@mcp.tool()
def niveles_disponibles(
    producto_id: int, cantidad: Decimal, limite: int = 10
) -> list[dict[str, Any]]:
    """Niveles donde cabe toda la cantidad del producto (peso y volumen); no mueve nada."""
    with sesion_lectura() as db:
        return q.niveles_disponibles(db, producto_id, cantidad, limite)


@mcp.tool()
def estructura_almacen() -> dict[str, Any]:
    """Medidas del almacén y su estructura: zonas, pasillos, estantes y niveles con capacidades."""
    with sesion_lectura() as db:
        return q.estructura_almacen(db)
