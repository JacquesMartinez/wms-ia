from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, PlainSerializer
from pydantic_core import PydanticCustomError


class Pagina[T](BaseModel):
    """Respuesta paginada genérica: {items, total, pagina, tamano}."""

    items: list[T]
    total: int
    pagina: int
    tamano: int


# Decimales que viajan como número JSON (api.md: "números JSON"; el backend sigue usando Decimal).
DecimalJson = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


def decimal_positivo(etiqueta: str, max_digitos: int, decimales: int) -> Any:
    """Decimal > 0 con la precisión de la columna NUMERIC(max_digitos, decimales).

    Los mensajes salen en español ("La capacidad debe ser mayor que cero").
    """

    def validar(valor: Decimal) -> Decimal:
        if not valor.is_finite() or valor <= 0:
            raise PydanticCustomError("no_positivo", f"{etiqueta} debe ser mayor que cero")
        if -int(valor.as_tuple().exponent) > decimales:
            raise PydanticCustomError(
                "demasiados_decimales", f"{etiqueta} admite como máximo {decimales} decimales"
            )
        if valor >= Decimal(10) ** (max_digitos - decimales):
            raise PydanticCustomError("demasiado_grande", f"{etiqueta} es demasiado grande")
        return valor

    return Annotated[Decimal, AfterValidator(validar)]


class SalidaBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProductoRef(SalidaBase):
    id: int
    sku: str
    nombre: str


def _a_utc(valor: datetime) -> datetime:
    """SQLite devuelve fechas sin zona: se interpretan como UTC (RN-05)."""
    return valor.replace(tzinfo=UTC) if valor.tzinfo is None else valor.astimezone(UTC)


FechaUTC = Annotated[datetime, AfterValidator(_a_utc)]
