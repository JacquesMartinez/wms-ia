from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.comun import DecimalJson, FechaUTC, ProductoRef, SalidaBase, decimal_positivo

TipoMovimiento = Literal["ENTRADA", "SALIDA", "TRASLADO", "AJUSTE"]
Cantidad = decimal_positivo("La cantidad", 14, 3)


def _motivo_opcional(valor: str | None) -> str | None:
    valor = valor.strip() if valor else None
    return valor or None


MotivoOpcional = Annotated[str | None, Field(max_length=500), AfterValidator(_motivo_opcional)]


class _MovimientoBase(BaseModel):
    """usuario_id y fecha nunca vienen del cliente (RN-05): se rechazan como campo no permitido."""

    model_config = ConfigDict(extra="forbid")

    producto_id: int
    cantidad: Cantidad
    motivo: MotivoOpcional = None


class EntradaCreate(_MovimientoBase):
    tipo: Literal["ENTRADA"]
    destino_nivel_id: int


class SalidaCreate(_MovimientoBase):
    tipo: Literal["SALIDA"]
    origen_nivel_id: int


class TrasladoCreate(_MovimientoBase):
    tipo: Literal["TRASLADO"]
    origen_nivel_id: int
    destino_nivel_id: int

    @field_validator("destino_nivel_id")
    @classmethod
    def _distinto_del_origen(cls, destino: int, info: ValidationInfo) -> int:
        if destino == info.data.get("origen_nivel_id"):  # RN-02
            raise PydanticCustomError(
                "mismo_nivel", "La ubicación de origen y la de destino deben ser distintas"
            )
        return destino


MovimientoCreate = Annotated[
    EntradaCreate | SalidaCreate | TrasladoCreate, Field(discriminator="tipo")
]


def _motivo_ajuste(valor: str) -> str:
    valor = valor.strip()
    if len(valor) < 3:
        raise PydanticCustomError("motivo_corto", "El motivo debe tener al menos 3 caracteres")
    return valor


class AjusteCreate(BaseModel):
    """Sin cantidad: el AJUSTE es siempre el inverso total del original (P-08, AC-61).

    El original va en la ruta (`POST /movimientos/{id}/corregir`).
    """

    model_config = ConfigDict(extra="forbid")

    motivo: Annotated[str, Field(max_length=500), AfterValidator(_motivo_ajuste)]


class UsuarioRef(SalidaBase):
    id: int
    username: str
    nombre: str


class NivelRef(BaseModel):
    id: int
    ruta: str


class MovimientoOut(BaseModel):
    id: int
    tipo: TipoMovimiento
    producto: ProductoRef
    cantidad: DecimalJson
    origen: NivelRef | None
    destino: NivelRef | None
    usuario: UsuarioRef
    fecha: FechaUTC
    movimiento_ref_id: int | None
    motivo: str | None
    sugerencia_id: int | None
    ajustado_por_id: int | None
