"""Estado y eventos en vivo del almacén para el visor 3D (PR 14)."""

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core import bus_sse
from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES
from app.schemas.estado import EstadoOut
from app.services import estado_service

router = APIRouter(
    prefix="/almacen", tags=["almacén 3D"], dependencies=[Depends(require_roles(*ROLES))]
)


@router.get("/estado", response_model=EstadoOut)
def estado(db: Session = Depends(get_db)) -> EstadoOut:
    return estado_service.obtener_estado(db)


@router.get("/eventos")
async def eventos() -> StreamingResponse:
    """SSE: `inventario`, `alerta_stock` y `layout`, más `: ping` cada 25 s (AC-48).

    La autenticación (cabecera Authorization) la resuelve `require_roles` con `get_db`, una
    dependencia con `yield`. En FastAPI 0.115 (versión fijada en requirements.txt) esa sesión se
    cierra al volver la función, ANTES de enviar el cuerpo, así que el stream abierto no retiene
    conexiones del pool. El generador no usa sesión. Si se actualiza FastAPI a >= 0.118 (las
    dependencias con yield se cierran después de la respuesta) hay que revisarlo:
    `test_stream_no_retiene_la_sesion_de_bd` lo detecta.

    El bus es por proceso (ver `app/core/bus_sse.py`).
    """
    return StreamingResponse(
        bus_sse.flujo(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
