"""Chequeos previos del seed: detectan datos que el seed no creó antes de escribir nada."""

from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.estante import Estante
from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.zona import Zona

MEDIDAS_ESTANTE = (Decimal("3.5"), Decimal(1), Decimal(3))
CAMPOS_PRODUCTO = (
    "nombre", "categoria", "unidad_medida", "largo_m", "ancho_m", "alto_m", "peso_kg",
    "permite_decimales",
)  # fmt: skip


class ConflictoSeed(Exception):
    """La BD tiene datos que el seed no creó y que chocan con los suyos."""


def conflictos_zona(
    db: Session,
    codigo: str,
    nombre: str,
    cap: tuple[int, str],
    estructura: tuple[int, int, int],
    marca: str,
) -> list[str]:
    """Lista de motivos por los que la zona `codigo` existente no es una zona del seed."""
    zona = db.scalar(select(Zona).where(Zona.codigo == codigo))
    if zona is None:
        return []
    pasillos, estantes, niveles = estructura
    problemas = []
    if zona.nombre != nombre:
        problemas.append(f"nombre '{zona.nombre}' distinto de '{nombre}'")
    codigos_p = {f"P{i + 1}" for i in range(pasillos)}
    codigos_e = {f"E{i + 1}" for i in range(estantes)}
    filas = db.execute(
        select(Pasillo.codigo, Estante, Nivel)
        .join(Estante, Estante.pasillo_id == Pasillo.id, isouter=True)
        .join(Nivel, Nivel.estante_id == Estante.id, isouter=True)
        .where(Pasillo.zona_id == zona.id)
    ).all()
    for codigo_p, estante, nivel in filas:
        if codigo_p not in codigos_p:
            problemas.append(f"pasillo extra {codigo_p}")
        if estante is not None and (
            estante.codigo not in codigos_e
            or (estante.largo_m, estante.fondo_m, estante.alto_m) != MEDIDAS_ESTANTE
        ):
            problemas.append(f"estante {codigo_p}/{estante.codigo} extra o con otras medidas")
        if nivel is not None and (
            nivel.numero > niveles
            or (nivel.capacidad_kg, nivel.capacidad_m3) != (Decimal(cap[0]), Decimal(cap[1]))
        ):
            problemas.append(f"nivel {nivel.id} extra o con otra capacidad")
    problemas += _conflictos_stock(db, zona.id, marca)
    return [f"Zona '{codigo}' ya existe y no es del seed: {p}" for p in sorted(set(problemas))]


def _conflictos_stock(db: Session, zona_id: int, marca: str) -> list[str]:
    ids = select(Nivel.id).join(Estante).join(Pasillo).where(Pasillo.zona_id == zona_id)
    ajenos = db.scalar(
        select(func.count())
        .select_from(Movimiento)
        .where(
            or_(Movimiento.origen_nivel_id.in_(ids), Movimiento.destino_nivel_id.in_(ids)),
            or_(Movimiento.motivo.is_(None), Movimiento.motivo.not_like(f"{marca}%")),
        )
    )
    problemas = [f"{ajenos} movimientos que no son del seed"] if ajenos else []
    hay_stock = db.scalar(
        select(Inventario.producto_id).where(Inventario.nivel_id.in_(ids), Inventario.cantidad > 0)
    )
    hay_marca = db.scalar(select(Movimiento.id).where(Movimiento.motivo.like(f"{marca}%")).limit(1))
    if hay_stock is not None and hay_marca is None:
        problemas.append("tiene stock que no proviene del seed")
    return problemas


def conflictos_productos(db: Session, filas: list[dict]) -> list[str]:
    """SKU del seed que existen inactivos o con datos distintos."""
    existentes = {
        p.sku: p
        for p in db.scalars(select(Producto).where(Producto.sku.in_([f["sku"] for f in filas])))
    }
    problemas = []
    for fila in filas:
        p = existentes.get(fila["sku"])
        if p is None:
            continue
        if not p.activo:
            problemas.append(f"El SKU {p.sku} ya existe y está inactivo")
        elif any(getattr(p, c) != fila[c] for c in CAMPOS_PRODUCTO):
            problemas.append(f"El SKU {p.sku} ya existe con datos distintos a los del seed")
    return problemas
