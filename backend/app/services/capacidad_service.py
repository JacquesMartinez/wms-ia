"""Capacidad de un nivel (RN-03): carga en kg y m³ contra `capacidad_kg` y `capacidad_m3`."""

from decimal import ROUND_CEILING, Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.nivel import Nivel
from app.models.producto import Producto
from app.services import ocupacion_service
from app.services.rutas import rutas_niveles

_MILESIMA = Decimal("0.001")


def fmt(valor: Decimal) -> str:
    """Sin ceros sobrantes: 5.000 -> '5'. Hacia arriba a 3 decimales (nunca oculta un exceso)."""
    texto = f"{valor.quantize(_MILESIMA, rounding=ROUND_CEILING):f}"
    return texto.rstrip("0").rstrip(".") if "." in texto else texto


def verificar_capacidad(db: Session, nivel_id: int, producto: Producto, cantidad: Decimal) -> None:
    """400 si agregar `cantidad` del producto supera los kg o los m³ del nivel (100 % es válido).

    El llamador debe tener el nivel bloqueado (FOR UPDATE) antes de calcular la carga.
    """
    nivel = db.get(Nivel, nivel_id)
    cero = ocupacion_service.CERO
    carga_kg, carga_m3 = ocupacion_service.cargas_por_nivel(db, [nivel_id]).get(
        nivel_id, (cero, cero)
    )
    nueva_kg = carga_kg + cantidad * producto.peso_kg
    nueva_m3 = carga_m3 + cantidad * producto.volumen_m3
    for nueva, capacidad, unidad in (
        (nueva_kg, nivel.capacidad_kg, "kg"),
        (nueva_m3, nivel.capacidad_m3, "m³"),
    ):
        if nueva > capacidad:
            ruta = rutas_niveles(db, [nivel_id])[nivel_id]
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Capacidad excedida en el nivel {ruta}: "
                    f"{fmt(nueva)} {unidad} de {fmt(capacidad)} {unidad}"
                ),
            )
