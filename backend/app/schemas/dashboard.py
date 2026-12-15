from typing import Literal

from pydantic import BaseModel

from app.schemas.comun import DecimalJson, FechaUTC, ProductoRef
from app.schemas.movimientos import MovimientoOut


class Ocupacion(BaseModel):
    """Ocupación agregada (RN-11): `pct = max(pct_kg, pct_m3)`, todos a 1 decimal (P-11)."""

    carga_kg: DecimalJson
    capacidad_kg: DecimalJson
    pct_kg: DecimalJson
    carga_m3: DecimalJson
    capacidad_m3: DecimalJson
    pct_m3: DecimalJson
    pct: DecimalJson
    color: Literal["verde", "amarillo", "rojo"]


class ZonaRef(BaseModel):
    id: int
    codigo: str
    nombre: str


class OcupacionZona(Ocupacion):
    zona: ZonaRef


class AlertaOut(BaseModel):
    producto: ProductoRef
    stock_total: DecimalJson
    stock_minimo: DecimalJson
    faltante: DecimalJson


class DashboardOut(BaseModel):
    ocupacion_general: Ocupacion
    ocupacion_por_zona: list[OcupacionZona]
    bajo_minimo: list[AlertaOut]
    movimientos_recientes: list[MovimientoOut]
    movimientos_hoy: int
    generado_en: FechaUTC
