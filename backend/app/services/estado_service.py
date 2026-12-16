"""Estado de ocupación de todos los niveles activos (RN-11, AC-45) para el visor 3D."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.modelo3d import Modelo3D
from app.models.nivel import Nivel
from app.schemas.estado import EstadoOut, NivelEstado
from app.services import ocupacion_service


def obtener_estado(db: Session) -> EstadoOut:
    """3 consultas fijas (niveles activos, cargas, versión publicada), sin importar el tamaño.

    El color sale de `ocupacion_service.calcular_ocupacion`: el visor no recalcula umbrales.
    """
    cargas = ocupacion_service.cargas_por_nivel(db)
    cero = (ocupacion_service.CERO, ocupacion_service.CERO)
    niveles: list[NivelEstado] = []
    for nivel in db.scalars(select(Nivel).where(Nivel.activo.is_(True)).order_by(Nivel.id)):
        kg, m3 = cargas.get(nivel.id, cero)
        pct, color = ocupacion_service.calcular_ocupacion(nivel, kg, m3)
        niveles.append(
            NivelEstado(nivel_id=nivel.id, carga_kg=kg, carga_m3=m3, ocupacion_pct=pct, color=color)
        )
    version = db.scalar(select(Modelo3D.version).where(Modelo3D.estado == "publicado"))
    return EstadoOut(generado_en=datetime.now(UTC), layout_version=version, niveles=niveles)
