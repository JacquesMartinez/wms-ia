from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.comun import DecimalJson, decimal_positivo

Largo = decimal_positivo("El largo", 8, 2)
Ancho = decimal_positivo("El ancho", 8, 2)
Alto = decimal_positivo("El alto", 6, 2)


def _coordenada(valor: Decimal) -> Decimal:
    if not valor.is_finite() or valor < 0:
        raise PydanticCustomError("coordenada", "La coordenada de la entrada debe ser 0 o mayor")
    if valor >= Decimal(10) ** 6:
        raise PydanticCustomError("coordenada", "La coordenada de la entrada es demasiado grande")
    if -int(valor.as_tuple().exponent) > 2:
        raise PydanticCustomError("coordenada", "La entrada admite como máximo 2 decimales")
    return valor


Coordenada = Annotated[Decimal, AfterValidator(_coordenada)]


class EntradaIn(BaseModel):
    x: Coordenada
    z: Coordenada


class EntradaOut(BaseModel):
    x: DecimalJson
    z: DecimalJson


class AlmacenUpdate(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    largo_m: Largo
    ancho_m: Ancho
    alto_m: Alto
    entrada: EntradaIn

    @field_validator("nombre")
    @classmethod
    def _nombre(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise PydanticCustomError("nombre_vacio", "El nombre no puede estar vacío")
        return valor

    @model_validator(mode="after")
    def _entrada_dentro_de_limites(self) -> "AlmacenUpdate":
        if self.entrada.x > self.largo_m or self.entrada.z > self.ancho_m:
            raise PydanticCustomError(
                "entrada_fuera", "La entrada debe estar dentro de los límites del almacén"
            )
        return self


class AlmacenOut(BaseModel):
    nombre: str
    largo_m: DecimalJson
    ancho_m: DecimalJson
    alto_m: DecimalJson
    entrada: EntradaOut
