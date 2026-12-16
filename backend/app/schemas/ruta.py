"""Búsqueda 3D y ruta más corta (specs/api.md, GET /almacen/buscar y /almacen/ruta)."""

from typing import Literal

from pydantic import BaseModel

from app.schemas.comun import DecimalJson, ProductoRef


class RutaOut(BaseModel):
    encontrada: bool
    motivo: Literal["ok", "sin_camino", "sin_layout"]
    puntos: list[tuple[float, float]]  # [x, z] en metros, solo vértices
    longitud_m: float | None
    mensaje: str | None


class NivelBuscado(BaseModel):
    nivel_id: int
    estante_id: int
    ruta: str
    cantidad: DecimalJson
    en_layout: bool  # false: tiene stock pero el layout publicado no lo dibuja (desactualizado)


class BusquedaOut(BaseModel):
    producto: ProductoRef
    niveles: list[NivelBuscado]
