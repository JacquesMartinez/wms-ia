from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.comun import DecimalJson

MSG_FACTOR = "El factor de reposición debe ser mayor o igual a 1"
MSG_ANCHO = "El ancho mínimo de pasillo debe ser mayor que cero"
MSG_VENTANA = "La ventana de rotación debe estar entre 1 y 365 días"


def _decimales(valor: Decimal) -> int:
    return -int(valor.as_tuple().exponent)


class ConfiguracionUpdate(BaseModel):
    factor_reposicion: Decimal
    ancho_min_pasillo_m: Decimal
    ventana_rotacion_dias: int

    @field_validator("factor_reposicion")
    @classmethod
    def _factor(cls, valor: Decimal) -> Decimal:
        if not valor.is_finite() or valor < 1:
            raise PydanticCustomError("factor", MSG_FACTOR)
        if _decimales(valor) > 2 or valor >= 1000:
            raise PydanticCustomError(
                "factor_precision",
                "El factor de reposición admite hasta 2 decimales y menos de 1000",
            )
        return valor

    @field_validator("ancho_min_pasillo_m")
    @classmethod
    def _ancho(cls, valor: Decimal) -> Decimal:
        if not valor.is_finite() or valor <= 0:
            raise PydanticCustomError("ancho", MSG_ANCHO)
        if _decimales(valor) > 2 or valor >= 100:
            raise PydanticCustomError(
                "ancho_precision",
                "El ancho mínimo de pasillo admite hasta 2 decimales y menos de 100",
            )
        return valor

    @field_validator("ventana_rotacion_dias")
    @classmethod
    def _ventana(cls, valor: int) -> int:
        if not 1 <= valor <= 365:
            raise PydanticCustomError("ventana", MSG_VENTANA)
        return valor


class ActualizadoPor(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str


class ConfiguracionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    factor_reposicion: DecimalJson
    ancho_min_pasillo_m: DecimalJson
    ventana_rotacion_dias: int
    actualizado_en: datetime | None = None
    actualizado_por: ActualizadoPor | None = Field(default=None, validation_alias="actualizador")
