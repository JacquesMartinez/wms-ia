from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.comun import DecimalJson, ProductoRef, decimal_positivo


class MensajeHistorial(BaseModel):
    rol: Literal["usuario", "asistente"]
    texto: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ChatIn(BaseModel):
    pregunta: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]
    historial: list[MensajeHistorial] = Field(default_factory=list, max_length=10)


class HerramientaUsada(BaseModel):
    nombre: str
    argumentos: dict[str, Any]


class ChatOut(BaseModel):
    respuesta: str
    herramientas_usadas: list[HerramientaUsada]
    consulta_id: int
    nivel_ids: list[int]


class SugerenciaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    producto_id: int
    cantidad: decimal_positivo("La cantidad", 14, 3)  # type: ignore[valid-type]
    origen_nivel_id: int | None = None


class Propuesta(BaseModel):
    nivel_id: int
    ruta: str
    orden: int
    justificacion: str
    ocupacion_resultante_pct: float


class SugerenciaOut(BaseModel):
    id: int
    producto: ProductoRef
    cantidad: DecimalJson
    origen_nivel_id: int | None = None
    estado: Literal["pendiente", "confirmada", "ignorada"]
    consulta_id: int | None
    fuente: Literal["llm", "determinista"]
    propuestas: list[Propuesta]
    nivel_confirmado_id: int | None = None
    mensaje: str | None = None


class ConfirmarIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nivel_id: int
