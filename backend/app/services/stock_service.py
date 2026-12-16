"""Consulta de existencias y localización de productos (AC-23, AC-29, AC-79). Solo lectura."""

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.estante import Estante
from app.models.inventario import Inventario
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.zona import Zona
from app.schemas.comun import Pagina
from app.schemas.stock import StockOut, StockProductoOut, UbicacionStock
from app.schemas.ubicaciones import NivelOut, ProductoRef
from app.services.producto_service import condicion_texto
from app.services.ubicacion_service import rutas_niveles

_UBICACION = (
    select(Inventario, Nivel, Estante.codigo, Pasillo.codigo, Zona.codigo)
    .join(Nivel, Nivel.id == Inventario.nivel_id)
    .join(Estante, Estante.id == Nivel.estante_id)
    .join(Pasillo, Pasillo.id == Estante.pasillo_id)
    .join(Zona, Zona.id == Pasillo.zona_id)
    .where(Inventario.cantidad > 0)
)


def _armar(productos: list[Producto], filas: list[tuple]) -> list[StockProductoOut]:
    por_producto: dict[int, list[UbicacionStock]] = {p.id: [] for p in productos}
    for inv, nivel, estante, pasillo, zona in filas:
        por_producto[inv.producto_id].append(
            UbicacionStock(
                nivel_id=nivel.id,
                zona=zona,
                pasillo=pasillo,
                estante=estante,
                nivel=nivel.numero,
                ruta=f"Zona {zona} › Pasillo {pasillo} › Estante {estante} › Nivel {nivel.numero}",
                cantidad=inv.cantidad,
            )
        )
    return [
        StockProductoOut(
            producto=ProductoRef.model_validate(p),
            total=sum((u.cantidad for u in por_producto[p.id]), Decimal(0)),
            sin_stock=not por_producto[p.id],
            ubicaciones=por_producto[p.id],
        )
        for p in productos
    ]


def _con_ubicaciones(db: Session, productos: list[Producto]) -> list[StockProductoOut]:
    if not productos:
        return []
    filas = db.execute(
        _UBICACION.where(Inventario.producto_id.in_([p.id for p in productos])).order_by(
            Zona.codigo, Pasillo.codigo, Estante.codigo, Nivel.numero
        )
    ).all()
    return _armar(productos, [tuple(f) for f in filas])


def stock_de_producto(db: Session, producto: Producto) -> StockProductoOut:
    """Total y ubicaciones de un producto ya cargado (lo usan la API y las herramientas MCP)."""
    return _con_ubicaciones(db, [producto])[0]


def stock_producto(db: Session, producto_id: int) -> StockProductoOut:
    producto = db.get(Producto, producto_id)
    if producto is None:
        raise HTTPException(status_code=404, detail=f"Producto {producto_id} no encontrado")
    return stock_de_producto(db, producto)


def buscar(
    db: Session, q: str, limite: int, *, solo_con_stock: bool = False
) -> list[StockProductoOut]:
    """Productos activos por SKU o parte del nombre, con sus ubicaciones y cantidades.

    Con `solo_con_stock` se excluyen los productos sin existencias antes de aplicar el límite.
    """
    consulta = select(Producto).where(Producto.activo.is_(True), condicion_texto(q))
    if solo_con_stock:
        consulta = consulta.where(
            select(Inventario.producto_id)
            .where(Inventario.producto_id == Producto.id, Inventario.cantidad > 0)
            .exists()
        )
    productos = list(db.scalars(consulta.order_by(Producto.sku).limit(limite)))
    return _con_ubicaciones(db, productos)


def listar(
    db: Session,
    *,
    producto_id: int | None,
    nivel_id: int | None,
    zona_id: int | None,
    pagina: int,
    tamano: int,
) -> Pagina[StockOut]:
    filtros = []
    if producto_id is not None:
        filtros.append(Inventario.producto_id == producto_id)
    if nivel_id is not None:
        filtros.append(Inventario.nivel_id == nivel_id)
    if zona_id is not None:
        filtros.append(Zona.id == zona_id)
    base = _UBICACION.where(*filtros)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    filas = db.execute(
        base.add_columns(Producto)
        .join(Producto, Producto.id == Inventario.producto_id)
        .order_by(Producto.sku, Inventario.nivel_id)
        .limit(tamano)
        .offset((pagina - 1) * tamano)
    ).all()
    rutas = rutas_niveles(db, {f[1].id for f in filas})
    items = [
        StockOut(
            producto=ProductoRef.model_validate(f[5]),
            nivel=NivelOut(
                id=f[1].id,
                estante_id=f[1].estante_id,
                numero=f[1].numero,
                alto_m=f[1].alto_m,
                capacidad_kg=f[1].capacidad_kg,
                capacidad_m3=f[1].capacidad_m3,
                activo=f[1].activo,
                ruta=rutas[f[1].id],
            ),
            cantidad=f[0].cantidad,
        )
        for f in filas
    ]
    return Pagina[StockOut](items=items, total=total, pagina=pagina, tamano=tamano)
