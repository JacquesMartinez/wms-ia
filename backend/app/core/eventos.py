"""Punto de extensión para eventos de dominio (el SSE de /almacen/eventos llega en otro PR).

`movimiento_service` publica `inventario` tras confirmar la transacción; quien quiera reaccionar
(p. ej. el bus SSE) se registra con `suscribir`. Un suscriptor que falla no afecta al movimiento.
"""

import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

Suscriptor = Callable[[str, dict[str, Any]], None]
_suscriptores: list[Suscriptor] = []


def suscribir(suscriptor: Suscriptor) -> None:
    _suscriptores.append(suscriptor)


def publicar(evento: str, datos: dict[str, Any]) -> None:
    for suscriptor in _suscriptores:
        try:
            suscriptor(evento, datos)
        except Exception:
            logger.exception("Falló un suscriptor del evento %s", evento)
