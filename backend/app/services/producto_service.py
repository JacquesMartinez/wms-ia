"""CRUD de productos (admin y supervisor escriben), stock total y regla P-12 (AC-60)."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import ColumnElement, Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import eventos
from app.core.cantidades import MSG_SOLO_ENTERAS, es_entera
from app.core.errores import ErrorNegocio
from app.models.inventario import Inventario
from app.models.nivel import Nivel
from app.models.producto import Producto
from app.schemas.comun import Pagina
from app.schemas.productos import ProductoCreate, ProductoOut, ProductoUpdate
from app.services import movimiento_service, ocupacion_service
from app.services.ubicacion_service import rutas_niveles

CAMPOS_FISICOS = ("largo_m", "ancho_m", "alto_m", "peso_kg")
STOCK_SQ = (
    select(func.coalesce(func.sum(Inventario.cantidad), 0))
    .where(Inventario.producto_id == Producto.id)
    .correlate(Producto)
    .scalar_subquery()
)


def _fmt(valor: Decimal) -> str:
    texto = f"{valor:f}"
    return texto.rstrip("0").rstrip(".") if "." in texto else texto


def patron_ilike(texto: str) -> str:
    """`%texto%` con los comodines de LIKE escapados (la búsqueda es literal)."""
    limpio = texto.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{limpio}%"


def condicion_texto(texto: str) -> ColumnElement[bool]:
    """Coincidencia por SKU o parte del nombre, sin distinguir mayúsculas (AC-29)."""
    patron = patron_ilike(texto)
    return or_(Producto.sku.ilike(patron, escape="\\"), Producto.nombre.ilike(patron, escape="\\"))


def _salida(producto: Producto, stock_total: Decimal) -> ProductoOut:
    base = {c.key: getattr(producto, c.key) for c in Producto.__table__.columns}
    return ProductoOut(
        **base, stock_total=stock_total, bajo_minimo=stock_total < producto.stock_minimo
    )


def _seleccion() -> Select[Any]:
    return select(Producto, STOCK_SQ.label("stock_total"))


def _por_consulta(db: Session, consulta: Select[Any], detalle_404: str) -> ProductoOut:
    fila = db.execute(consulta).first()
    if fila is None:
        raise HTTPException(status_code=404, detail=detalle_404)
    return _salida(fila[0], Decimal(fila[1]))


def obtener(db: Session, producto_id: int) -> ProductoOut:
    return _por_consulta(
        db,
        _seleccion().where(Producto.id == producto_id),
        f"Producto {producto_id} no encontrado",
    )


def obtener_por_sku(db: Session, sku: str) -> ProductoOut:
    return _por_consulta(
        db,
        _seleccion().where(Producto.sku == sku.strip().upper()),
        f"Producto con SKU {sku.strip().upper()} no encontrado",
    )


def listar(
    db: Session,
    *,
    q: str | None,
    categoria: str | None,
    bajo_minimo: bool | None,
    activo: bool | None,
    pagina: int,
    tamano: int,
) -> Pagina[ProductoOut]:
    filtros: list[ColumnElement[bool]] = []
    if q and q.strip():
        filtros.append(condicion_texto(q))
    if categoria:
        filtros.append(func.lower(Producto.categoria) == categoria.strip().lower())
    if activo is not None:
        filtros.append(Producto.activo.is_(activo))
    if bajo_minimo is not None:
        filtros.append(
            (STOCK_SQ < Producto.stock_minimo)
            if bajo_minimo
            else (STOCK_SQ >= Producto.stock_minimo)
        )
    total = db.scalar(select(func.count()).select_from(Producto).where(*filtros)) or 0
    filas = db.execute(
        _seleccion()
        .where(*filtros)
        .order_by(Producto.sku)
        .limit(tamano)
        .offset((pagina - 1) * tamano)
    )
    items = [_salida(p, Decimal(s)) for p, s in filas]
    return Pagina[ProductoOut](items=items, total=total, pagina=pagina, tamano=tamano)


def categorias(db: Session) -> list[str]:
    """Categorías en uso, para el filtro y para no escribir la misma de dos maneras."""
    return sorted(db.scalars(select(Producto.categoria).distinct()), key=str.casefold)


def crear(db: Session, datos: ProductoCreate) -> ProductoOut:
    if db.scalar(select(Producto.id).where(Producto.sku == datos.sku)) is not None:
        raise HTTPException(status_code=409, detail=f"Ya existe un producto con el SKU {datos.sku}")
    producto = Producto(**datos.model_dump())
    db.add(producto)
    try:
        db.commit()
    except IntegrityError as exc:  # carrera entre dos altas con el mismo SKU
        db.rollback()
        raise HTTPException(
            status_code=409, detail=f"Ya existe un producto con el SKU {datos.sku}"
        ) from exc
    return obtener(db, producto.id)


def _bloquear(db: Session, producto_id: int) -> Producto:
    producto = db.scalar(select(Producto).where(Producto.id == producto_id).with_for_update())
    if producto is None:
        raise HTTPException(status_code=404, detail=f"Producto {producto_id} no encontrado")
    return producto


def _filas_stock(db: Session, producto_id: int) -> list[Inventario]:
    """Filas con stock del producto y sus niveles, bloqueados (serializa con movimientos)."""
    filas = list(
        db.scalars(
            select(Inventario)
            .where(Inventario.producto_id == producto_id, Inventario.cantidad > 0)
            .order_by(Inventario.nivel_id)
            .with_for_update()
        )
    )
    if filas:
        db.execute(
            select(Nivel.id)
            .where(Nivel.id.in_([f.nivel_id for f in filas]))
            .order_by(Nivel.id)
            .with_for_update(key_share=True)
        )
    return filas


def verificar_capacidad_niveles(
    db: Session, producto: Producto, filas: list[Inventario], nuevos: dict[str, Decimal]
) -> None:
    """P-12 / AC-60: peso o medidas nuevos no pueden dejar un nivel sobre su capacidad."""
    nuevo = {c: nuevos.get(c, getattr(producto, c)) for c in CAMPOS_FISICOS}
    vol_nuevo = nuevo["largo_m"] * nuevo["ancho_m"] * nuevo["alto_m"]
    cargas = ocupacion_service.cargas_por_nivel(db, [f.nivel_id for f in filas])
    niveles = {n.id: n for n in db.scalars(select(Nivel).where(Nivel.id.in_(list(cargas))))}
    rutas = rutas_niveles(db, list(cargas))
    excedidos: list[int] = []
    detalles: list[str] = []
    for fila in filas:
        nivel = niveles[fila.nivel_id]
        kg, m3 = cargas[fila.nivel_id]
        d_kg = fila.cantidad * (nuevo["peso_kg"] - producto.peso_kg)
        d_m3 = fila.cantidad * (vol_nuevo - producto.volumen_m3)
        kg, m3 = kg + d_kg, m3 + d_m3
        # Solo cuenta si la carga aumenta: reducir peso o medidas siempre se permite.
        if d_kg > 0 and kg > nivel.capacidad_kg:
            detalles.append(f"{rutas[nivel.id]} ({_fmt(kg)} kg de {_fmt(nivel.capacidad_kg)} kg)")
        elif d_m3 > 0 and m3 > nivel.capacidad_m3:
            detalles.append(f"{rutas[nivel.id]} ({_fmt(m3)} m³ de {_fmt(nivel.capacidad_m3)} m³)")
        else:
            continue
        excedidos.append(nivel.id)
    if excedidos:
        raise ErrorNegocio(
            409,
            "El cambio dejaría por encima de su capacidad: " + "; ".join(detalles),
            niveles_excedidos=excedidos,
        )


def _verificar_enteros(
    producto: Producto, cambios: dict[str, Any], filas: list[Inventario]
) -> None:
    permite = cambios.get("permite_decimales", producto.permite_decimales)
    if permite:
        return
    if not es_entera(cambios.get("stock_minimo", producto.stock_minimo)):
        raise HTTPException(status_code=422, detail=MSG_SOLO_ENTERAS)
    if cambios.get("permite_decimales") is False and any(not es_entera(f.cantidad) for f in filas):
        raise HTTPException(
            status_code=409,
            detail="No se puede exigir cantidades enteras: el producto tiene stock fraccionario",
        )


def _cambios(datos: BaseModel) -> dict[str, Any]:
    return {k: v for k, v in datos.model_dump(exclude_unset=True).items() if v is not None}


def actualizar(db: Session, producto_id: int, datos: ProductoUpdate) -> ProductoOut:
    producto = _bloquear(db, producto_id)
    cambios = _cambios(datos)
    filas = _filas_stock(db, producto_id)
    _verificar_enteros(producto, cambios, filas)
    if cambios.get("activo") is False and filas:
        raise HTTPException(status_code=409, detail="No se puede desactivar un producto con stock")
    fisicos = {c: cambios[c] for c in CAMPOS_FISICOS if c in cambios}
    if fisicos and filas:
        verificar_capacidad_niveles(db, producto, filas, fisicos)
    antes = movimiento_service.en_alerta(db, producto)
    for campo, valor in cambios.items():
        setattr(producto, campo, valor)
    producto.actualizado_en = datetime.now(UTC)
    despues = movimiento_service.en_alerta(db, producto)
    db.commit()
    if despues != antes:  # p. ej. al subir o bajar stock_minimo (RN-06)
        eventos.publicar("alerta_stock", {"producto_id": producto_id, "bajo_minimo": despues})
    return obtener(db, producto_id)


def desactivar(db: Session, producto_id: int) -> None:
    """Baja lógica: solo con stock total 0."""
    producto = _bloquear(db, producto_id)
    if _filas_stock(db, producto_id):
        raise HTTPException(status_code=409, detail="No se puede desactivar un producto con stock")
    producto.activo = False
    producto.actualizado_en = datetime.now(UTC)
    db.commit()
