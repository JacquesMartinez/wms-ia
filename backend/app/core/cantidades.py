"""Validación de cantidades según el producto (P-09, AC-57, AC-58).

Función reutilizable: la usan productos (stock mínimo) y, en el PR de movimientos y sugerencias,
toda cantidad de entrada, salida, traslado o sugerencia.
"""

from decimal import Decimal

from fastapi import HTTPException

MSG_SOLO_ENTERAS = "Este producto solo admite cantidades enteras"
MSG_MAX_DECIMALES = "La cantidad admite como máximo 3 decimales"
MAX_DECIMALES = 3


def es_entera(cantidad: Decimal) -> bool:
    return cantidad == cantidad.to_integral_value()


def decimales(cantidad: Decimal) -> int:
    return max(0, -int(cantidad.as_tuple().exponent))


def validar_cantidad(permite_decimales: bool, cantidad: Decimal) -> None:
    """422 si la cantidad tiene más de 3 decimales o decimales en un producto entero."""
    if cantidad.is_finite() and decimales(cantidad.normalize()) > MAX_DECIMALES:
        raise HTTPException(status_code=422, detail=MSG_MAX_DECIMALES)
    if not permite_decimales and not es_entera(cantidad):
        raise HTTPException(status_code=422, detail=MSG_SOLO_ENTERAS)
