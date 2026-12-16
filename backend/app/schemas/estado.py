"""Estado en vivo del almacén para el visor 3D (specs/api.md, GET /almacen/estado)."""

from pydantic import BaseModel

from app.schemas.comun import DecimalJson, FechaUTC


class NivelEstado(BaseModel):
    nivel_id: int
    carga_kg: DecimalJson
    carga_m3: DecimalJson
    ocupacion_pct: DecimalJson
    color: str


class EstadoOut(BaseModel):
    generado_en: FechaUTC
    layout_version: int | None
    niveles: list[NivelEstado]
