"""Esquema del layout 3D (specs/almacen-3d.md, sección 3.3). Metros; y hacia arriba."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.comun import FechaUTC

Coord = Annotated[float, Field(allow_inf_nan=False)]
Medida = Annotated[float, Field(gt=0, allow_inf_nan=False)]
MAX_NIVELES_ESTANTE = 50


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EntradaLayout(_Estricto):
    x: Coord
    z: Coord


class AlmacenLayout(_Estricto):
    largo: Medida
    ancho: Medida
    alto: Medida
    entrada: EntradaLayout


class ZonaLayout(_Estricto):
    id: int
    codigo: str = Field(min_length=1, max_length=10)
    x: Coord
    z: Coord
    largo: Medida
    ancho: Medida


class PasilloLayout(_Estricto):
    id: int
    zona_id: int
    x1: Coord
    z1: Coord
    x2: Coord
    z2: Coord
    ancho: Medida

    @model_validator(mode="after")
    def _alineado(self) -> "PasilloLayout":
        horizontal = self.z1 == self.z2 and self.x1 != self.x2
        vertical = self.x1 == self.x2 and self.z1 != self.z2
        if not (horizontal or vertical):
            raise ValueError(
                f"El pasillo {self.id} debe ser horizontal o vertical y tener largo mayor que cero"
            )
        return self


class NivelLayout(_Estricto):
    nivel_id: int
    numero: int = Field(ge=1)
    y: float = Field(ge=0, allow_inf_nan=False)
    alto: Medida


class EstanteLayout(_Estricto):
    id: int
    pasillo_id: int
    x: Coord
    z: Coord
    largo: Medida
    fondo: Medida
    rotacion: Literal[0, 90, 180, 270]
    niveles: list[NivelLayout] = Field(max_length=MAX_NIVELES_ESTANTE)


def _repetidos(ids: list[int]) -> list[int]:
    return sorted({i for i in ids if ids.count(i) > 1})


class Layout(_Estricto):
    version: int = Field(ge=1)
    almacen: AlmacenLayout
    zonas: list[ZonaLayout] = Field(max_length=200)
    pasillos: list[PasilloLayout] = Field(max_length=1000)
    estantes: list[EstanteLayout] = Field(max_length=5000)

    @model_validator(mode="after")
    def _estructura(self) -> "Layout":
        for nombre in ("zonas", "pasillos", "estantes"):
            repetidos = _repetidos([e.id for e in getattr(self, nombre)])
            if repetidos:
                raise ValueError(f"Hay {nombre} con id repetido: {repetidos}")
        zonas = {z.id for z in self.zonas}
        pasillos = {p.id for p in self.pasillos}
        if any(p.zona_id not in zonas for p in self.pasillos):
            raise ValueError("Hay pasillos que apuntan a una zona que no está en el layout")
        if any(e.pasillo_id not in pasillos for e in self.estantes):
            raise ValueError("Hay estantes que apuntan a un pasillo que no está en el layout")
        return self


CodigoProblema = Literal[
    "NIVEL_FALTANTE",
    "NIVEL_DUPLICADO",
    "NIVEL_DESCONOCIDO",
    "NIVEL_EN_OTRO_ESTANTE",
    "ESTANTE_DESCONOCIDO",
    "PASILLO_DESCONOCIDO",
    "ZONA_DESCONOCIDA",
    "FUERA_DE_LIMITES",
    "SOLAPE_ESTANTES",
    "ESTANTE_SIN_PASILLO",
    "PASILLO_ANGOSTO",
    "ENTRADA_FUERA_DE_PERIMETRO",
    "PASILLO_FUERA_DE_LIMITES",
    "ZONA_FUERA_DE_LIMITES",
]


class ProblemaLayout(BaseModel):
    codigo: CodigoProblema
    mensaje: str
    nivel_id: int | None = None
    estante_id: int | None = None
    pasillo_id: int | None = None
    zona_id: int | None = None


class LayoutOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    estado: Literal["borrador", "publicado", "archivado"]
    layout: Layout
    valido: bool
    errores: list[ProblemaLayout]
    advertencias: list[ProblemaLayout]
    origen: Literal["ia", "determinista", "manual"]
    creado_en: FechaUTC
    publicado_en: FechaUTC | None


class LayoutPublicadoOut(BaseModel):
    publicado: bool
    layout: LayoutOut | None
    mensaje: str | None


class LayoutResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    estado: str
    origen: str
    creado_en: FechaUTC
    publicado_en: FechaUTC | None


class PropuestaIn(BaseModel):
    instrucciones: str | None = Field(default=None, max_length=500)


class BorradorIn(BaseModel):
    layout: Layout


class SincronizacionOut(BaseModel):
    publicado: bool
    desactualizado: bool
    niveles_faltantes: list[int]
    niveles_sobrantes: list[int]
    estructura_cambiada: bool
    mensaje: str | None


# Respuesta del LLM: solo posiciones (sección 6.2); el resto lo ensambla el backend.
class _Ignora(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ZonaLLM(_Ignora):
    id: int
    x: Coord
    z: Coord
    largo: Medida
    ancho: Medida


class PasilloLLM(_Ignora):
    id: int
    x1: Coord
    z1: Coord
    x2: Coord
    z2: Coord


class EstanteLLM(_Ignora):
    id: int
    x: Coord
    z: Coord
    rotacion: Literal[0, 90, 180, 270]


class PropuestaLLM(_Ignora):
    zonas: list[ZonaLLM]
    pasillos: list[PasilloLLM]
    estantes: list[EstanteLLM]
