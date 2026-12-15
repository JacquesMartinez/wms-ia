from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic_core import PydanticCustomError

from app.schemas.comun import DecimalJson, decimal_positivo

Capacidad = decimal_positivo("La capacidad", 10, 2)
CapacidadM3 = decimal_positivo("La capacidad", 10, 3)
AnchoPasillo = decimal_positivo("El ancho", 5, 2)
Largo = decimal_positivo("El largo", 6, 2)
Fondo = decimal_positivo("El fondo", 6, 2)
Alto = decimal_positivo("El alto", 6, 2)


def _codigo(valor: str) -> str:
    valor = valor.strip().upper()
    if not 1 <= len(valor) <= 10:
        raise PydanticCustomError("codigo", "El código debe tener entre 1 y 10 caracteres")
    return valor


def _texto(valor: str) -> str:
    valor = valor.strip()
    if not valor:
        raise PydanticCustomError("texto_vacio", "El nombre no puede estar vacío")
    return valor


Codigo = Annotated[str, AfterValidator(_codigo)]
Nombre = Annotated[str, Field(max_length=80), AfterValidator(_texto)]


class SalidaBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Zonas ---
class ZonaCreate(BaseModel):
    codigo: Codigo
    nombre: Nombre
    descripcion: str | None = None


class ZonaUpdate(BaseModel):
    codigo: Codigo | None = None
    nombre: Nombre | None = None
    descripcion: str | None = None


class ZonaOut(SalidaBase):
    id: int
    codigo: str
    nombre: str
    descripcion: str | None


# --- Pasillos ---
class PasilloCreate(BaseModel):
    zona_id: int
    codigo: Codigo
    ancho_m: AnchoPasillo = Decimal("3.00")


class PasilloUpdate(BaseModel):
    codigo: Codigo | None = None
    ancho_m: AnchoPasillo | None = None


class PasilloOut(SalidaBase):
    id: int
    zona_id: int
    codigo: str
    ancho_m: DecimalJson


# --- Estantes ---
class EstanteCreate(BaseModel):
    pasillo_id: int
    codigo: Codigo
    largo_m: Largo
    fondo_m: Fondo
    alto_m: Alto


class EstanteUpdate(BaseModel):
    codigo: Codigo | None = None
    largo_m: Largo | None = None
    fondo_m: Fondo | None = None
    alto_m: Alto | None = None


class EstanteOut(SalidaBase):
    id: int
    pasillo_id: int
    codigo: str
    largo_m: DecimalJson
    fondo_m: DecimalJson
    alto_m: DecimalJson


# --- Niveles ---
class NivelCreate(BaseModel):
    estante_id: int
    numero: int = Field(ge=1, le=32767)
    alto_m: Alto
    capacidad_kg: Capacidad
    capacidad_m3: CapacidadM3


class NivelUpdate(BaseModel):
    alto_m: Alto | None = None
    capacidad_kg: Capacidad | None = None
    capacidad_m3: CapacidadM3 | None = None
    activo: bool | None = None


class NivelOut(BaseModel):
    id: int
    estante_id: int
    numero: int
    alto_m: DecimalJson
    capacidad_kg: DecimalJson
    capacidad_m3: DecimalJson
    activo: bool
    ruta: str


class NivelArbol(NivelOut):
    """Nivel con su ocupación (RN-11) para el árbol."""

    carga_kg: DecimalJson
    carga_m3: DecimalJson
    ocupacion_pct: DecimalJson
    color: str


class EstanteArbol(EstanteOut):
    niveles: list[NivelArbol]


class PasilloArbol(PasilloOut):
    estantes: list[EstanteArbol]


class ZonaArbol(ZonaOut):
    pasillos: list[PasilloArbol]


class ProductoRef(SalidaBase):
    id: int
    sku: str
    nombre: str


class ContenidoNivel(BaseModel):
    producto: ProductoRef
    cantidad: DecimalJson


class MovimientoResumen(BaseModel):
    """Marcador: se completa con MovimientoOut cuando exista el módulo de movimientos."""

    id: int


class NivelDetalle(BaseModel):
    nivel: NivelOut
    contenido: list[ContenidoNivel]
    carga_kg: DecimalJson
    carga_m3: DecimalJson
    ocupacion_pct: DecimalJson
    color: str
    ultimos_movimientos: list[MovimientoResumen] = Field(default_factory=list)
