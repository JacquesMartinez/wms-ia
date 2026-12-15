from typing import Literal

from pydantic import BaseModel

from app.schemas.comun import DecimalJson, FechaUTC

Formato = Literal["json", "csv", "xlsx", "pdf"]


class UbicacionCantidad(BaseModel):
    ruta: str
    cantidad: DecimalJson


class FilaDisponibilidad(BaseModel):
    sku: str
    nombre: str
    categoria: str
    unidad_medida: str
    ubicaciones: list[UbicacionCantidad]
    total: DecimalJson


class ReporteDisponibilidad(BaseModel):
    generado_en: FechaUTC
    filas: list[FilaDisponibilidad]
    tiempo_generacion_ms: int = 0


class FilaReposicion(BaseModel):
    sku: str
    nombre: str
    stock_total: DecimalJson
    stock_minimo: DecimalJson
    cantidad_sugerida: DecimalJson


class ReporteReposicion(BaseModel):
    generado_en: FechaUTC
    factor: DecimalJson
    filas: list[FilaReposicion]
    mensaje: str | None = None
    tiempo_generacion_ms: int = 0
