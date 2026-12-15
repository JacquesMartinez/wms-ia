"""Ocupación de niveles (RN-11) y carga desde `inventario` (RN-03)."""

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventario import Inventario
from app.models.nivel import Nivel
from app.models.producto import Producto

CERO = Decimal(0)
UMBRAL_AMARILLO = Decimal(70)
UMBRAL_ROJO = Decimal(90)


def color_ocupacion(pct: Decimal) -> str:
    """Verde < 70, amarillo 70-90 (bordes incluidos), rojo > 90. Recibe el % ya redondeado."""
    if pct < UMBRAL_AMARILLO:
        return "verde"
    return "amarillo" if pct <= UMBRAL_ROJO else "rojo"


def calcular_ocupacion(nivel: Nivel, carga_kg: Decimal, carga_m3: Decimal) -> tuple[Decimal, str]:
    """% de ocupación = max(kg, m³) redondeado a 1 decimal (P-11) y su color."""
    pct_kg = carga_kg / nivel.capacidad_kg * 100
    pct_m3 = carga_m3 / nivel.capacidad_m3 * 100
    pct = max(pct_kg, pct_m3).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return pct, color_ocupacion(pct)


def cargas_por_nivel(
    db: Session, nivel_ids: Iterable[int] | None = None
) -> dict[int, tuple[Decimal, Decimal]]:
    """Carga (kg, m³) por nivel: Σ cantidad × peso_kg y Σ cantidad × volumen_m3."""
    consulta = (
        select(Inventario.nivel_id, Inventario.cantidad, Producto.peso_kg, Producto.volumen_m3)
        .join(Producto, Producto.id == Inventario.producto_id)
        .where(Inventario.cantidad > 0)
    )
    if nivel_ids is not None:
        consulta = consulta.where(Inventario.nivel_id.in_(list(nivel_ids)))
    cargas: dict[int, tuple[Decimal, Decimal]] = {}
    for nivel_id, cantidad, peso, volumen in db.execute(consulta):
        kg, m3 = cargas.get(nivel_id, (CERO, CERO))
        cargas[nivel_id] = (kg + cantidad * peso, m3 + cantidad * volumen)
    return cargas
