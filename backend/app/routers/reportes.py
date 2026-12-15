import time
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.schemas.reportes import Formato, ReporteDisponibilidad, ReporteReposicion
from app.services import reportes_export as export
from app.services import reportes_service as svc

# Operario sin acceso a reportes (P-07a, AC-73): 403.
router = APIRouter(
    prefix="/reportes",
    tags=["reportes"],
    dependencies=[Depends(require_roles("admin", "supervisor", "consulta"))],
)
CABECERA_TIEMPO = "X-Tiempo-Generacion-Ms"


def _responder(
    nombre: str,
    formato: Formato,
    generar: Callable[[], ReporteDisponibilidad | ReporteReposicion],
    response: Response,
) -> Response | ReporteDisponibilidad | ReporteReposicion:
    """Genera los datos una vez, los exporta al formato pedido y mide el tiempo total (AC-33)."""
    t0 = time.perf_counter()
    reporte = generar()
    if formato == "json":
        reporte.tiempo_generacion_ms = round((time.perf_counter() - t0) * 1000)
        response.headers[CABECERA_TIEMPO] = str(reporte.tiempo_generacion_ms)
        return reporte
    contenido = export.EXPORTADORES[formato](nombre, reporte)
    tipo, ext = export.TIPOS[formato]
    archivo = export.nombre_archivo(nombre, reporte.generado_en, ext)
    return Response(
        content=contenido,
        media_type=tipo,
        headers={
            "Content-Disposition": f'attachment; filename="{archivo}"',
            CABECERA_TIEMPO: str(round((time.perf_counter() - t0) * 1000)),
        },
    )


@router.get("/disponibilidad", response_model=ReporteDisponibilidad)
def disponibilidad(
    response: Response,
    formato: Formato = "json",
    categoria: Annotated[str | None, Query()] = None,
    zona_id: int | None = None,
    db: Session = Depends(get_db),
) -> Response | ReporteDisponibilidad | ReporteReposicion:
    return _responder(
        "disponibilidad", formato, lambda: svc.disponibilidad(db, categoria, zona_id), response
    )


@router.get("/reposicion", response_model=ReporteReposicion)
def reposicion(
    response: Response,
    formato: Formato = "json",
    db: Session = Depends(get_db),
) -> Response | ReporteDisponibilidad | ReporteReposicion:
    return _responder("reposicion", formato, lambda: svc.reposicion(db), response)
