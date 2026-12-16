"""Datos de los reportes de disponibilidad y reposición (AC-30, AC-31, AC-56).

Una sola función por reporte alimenta JSON, CSV, Excel y PDF (AC-32: mismos datos).
"""

from datetime import UTC, datetime
from decimal import ROUND_CEILING, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.estante import Estante
from app.models.inventario import Inventario
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.schemas.reportes import (
    FilaDisponibilidad,
    FilaReposicion,
    ReporteDisponibilidad,
    ReporteReposicion,
    UbicacionCantidad,
)
from app.services import configuracion_service
from app.services.rutas import rutas_niveles

MSG_SIN_REPOSICION = "No hay productos para reponer"
TRES_DECIMALES = Decimal("0.001")


def disponibilidad(
    db: Session, categoria: str | None = None, zona_id: int | None = None
) -> ReporteDisponibilidad:
    """Productos activos con su cantidad por ubicación completa y total.

    Con `zona_id` solo cuentan (y aparecen) los productos con stock en esa zona.
    """
    consulta = (
        select(Inventario.producto_id, Inventario.nivel_id, Inventario.cantidad)
        .join(Nivel, Nivel.id == Inventario.nivel_id)
        .where(Inventario.cantidad > 0)
    )
    if zona_id is not None:
        consulta = (
            consulta.join(Estante, Estante.id == Nivel.estante_id)
            .join(Pasillo, Pasillo.id == Estante.pasillo_id)
            .where(Pasillo.zona_id == zona_id)
        )
    por_producto: dict[int, list[tuple[int, Decimal]]] = {}
    for producto_id, nivel_id, cantidad in db.execute(consulta):
        por_producto.setdefault(producto_id, []).append((nivel_id, cantidad))
    rutas = rutas_niveles(db)
    productos = select(Producto).where(Producto.activo.is_(True))
    if categoria:
        productos = productos.where(Producto.categoria == categoria)
    filas: list[FilaDisponibilidad] = []
    for p in db.scalars(productos.order_by(Producto.sku)):
        ubic = sorted(por_producto.get(p.id, []), key=lambda u: rutas[u[0]])
        if zona_id is not None and not ubic:
            continue
        filas.append(
            FilaDisponibilidad(
                sku=p.sku,
                nombre=p.nombre,
                categoria=p.categoria,
                unidad_medida=p.unidad_medida,
                ubicaciones=[UbicacionCantidad(ruta=rutas[n], cantidad=c) for n, c in ubic],
                total=sum((c for _, c in ubic), Decimal(0)),
            )
        )
    return ReporteDisponibilidad(generado_en=datetime.now(UTC), filas=filas)


def cantidad_sugerida(p: Producto, stock: Decimal, factor: Decimal) -> Decimal:
    """stock_minimo x factor - stock; enteros hacia arriba si el producto no admite decimales."""
    bruto = p.stock_minimo * factor - stock
    if p.permite_decimales:
        return bruto.quantize(TRES_DECIMALES, rounding=ROUND_CEILING)
    return bruto.to_integral_value(rounding=ROUND_CEILING)


def reposicion(db: Session, factor: Decimal | None = None) -> ReporteReposicion:
    """Solo productos activos con stock total < stock_minimo (RN-06), mayor cantidad primero.

    `factor` lo pasan los llamadores de solo lectura (MCP) que no deben crear la fila de
    configuración; si es None se lee con `obtener_configuracion` (que la repone si falta).
    """
    if factor is None:
        factor = configuracion_service.obtener_configuracion(db).factor_reposicion
    stock = func.coalesce(func.sum(Inventario.cantidad), 0)
    consulta = (
        select(Producto, stock)
        .outerjoin(Inventario, Inventario.producto_id == Producto.id)
        .where(Producto.activo.is_(True))
        .group_by(Producto.id)
        .having(stock < Producto.stock_minimo)
    )
    filas = [
        FilaReposicion(
            sku=p.sku,
            nombre=p.nombre,
            stock_total=total,
            stock_minimo=p.stock_minimo,
            cantidad_sugerida=cantidad_sugerida(p, total, factor),
        )
        for p, total in db.execute(consulta)
    ]
    filas.sort(key=lambda f: (-f.cantidad_sugerida, f.sku))
    return ReporteReposicion(
        generado_en=datetime.now(UTC),
        factor=factor,
        filas=filas,
        mensaje=None if filas else MSG_SIN_REPOSICION,
    )
