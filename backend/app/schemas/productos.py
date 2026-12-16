from decimal import Decimal
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

from app.core.cantidades import MSG_SOLO_ENTERAS, decimales, es_entera
from app.schemas.comun import DecimalJson, decimal_positivo

Largo = decimal_positivo("El largo", 8, 4)
Ancho = decimal_positivo("El ancho", 8, 4)
Alto = decimal_positivo("El alto", 8, 4)
Peso = decimal_positivo("El peso", 10, 3)


def _stock_minimo(valor: Decimal) -> Decimal:
    if valor.is_finite():
        valor = valor.normalize() if valor else Decimal(0)  # 2.000 cuenta como 2
        if valor.as_tuple().exponent > 0:  # normalize() da 1E+1 para 10
            valor = valor.quantize(Decimal(1))
    if not valor.is_finite() or valor < 0:
        raise PydanticCustomError("negativo", "El stock mínimo no puede ser negativo")
    if decimales(valor) > 3:
        raise PydanticCustomError("decimales", "El stock mínimo admite como máximo 3 decimales")
    if valor >= Decimal(10) ** 11:
        raise PydanticCustomError("grande", "El stock mínimo es demasiado grande")
    return valor


def _texto(valor: str) -> str:
    valor = valor.strip()
    if not valor:
        raise PydanticCustomError("texto_vacio", "No puede estar vacío")
    return valor


StockMinimo = Annotated[Decimal, AfterValidator(_stock_minimo)]
Texto = Annotated[str, AfterValidator(_texto)]
Sku = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=40),
    AfterValidator(str.upper),
]
NombreProducto = Annotated[str, Field(max_length=150), AfterValidator(_texto)]
Categoria = Annotated[str, Field(max_length=60), AfterValidator(_texto)]
Unidad = Annotated[str, Field(max_length=20), AfterValidator(_texto)]


class ProductoCreate(BaseModel):
    sku: Sku
    nombre: NombreProducto
    categoria: Categoria
    unidad_medida: Unidad = "unidad"
    largo_m: Largo
    ancho_m: Ancho
    alto_m: Alto
    peso_kg: Peso
    permite_decimales: bool = False
    stock_minimo: StockMinimo = Decimal(0)

    @field_validator("stock_minimo")
    @classmethod
    def _entero_si_no_permite(cls, valor: Decimal, info: ValidationInfo) -> Decimal:
        if info.data.get("permite_decimales") is False and not es_entera(valor):
            raise PydanticCustomError("solo_enteras", MSG_SOLO_ENTERAS)
        return valor


class ProductoUpdate(BaseModel):
    """PATCH: todo opcional y sin `sku` (un `null` se ignora). La regla de enteros se aplica
    en el servicio contra el valor resultante."""

    nombre: NombreProducto | None = None
    categoria: Categoria | None = None
    unidad_medida: Unidad | None = None
    largo_m: Largo | None = None
    ancho_m: Ancho | None = None
    alto_m: Alto | None = None
    peso_kg: Peso | None = None
    permite_decimales: bool | None = None
    stock_minimo: StockMinimo | None = None
    activo: bool | None = None


class ProductoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    nombre: str
    categoria: str
    unidad_medida: str
    largo_m: DecimalJson
    ancho_m: DecimalJson
    alto_m: DecimalJson
    volumen_m3: DecimalJson
    peso_kg: DecimalJson
    stock_minimo: DecimalJson
    permite_decimales: bool
    activo: bool
    stock_total: DecimalJson
    bajo_minimo: bool
