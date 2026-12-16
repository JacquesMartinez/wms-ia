from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints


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
