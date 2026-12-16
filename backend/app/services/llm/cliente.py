"""Único punto de acceso al LLM (AC-40): proveedor openrouter, ollama o mock.

El resto del código llama a `completar`; nunca importa el SDK `openai` directamente. Cualquier
fallo del proveedor (red, timeout, 4xx/5xx, respuesta vacía) se traduce a `ErrorLLM`.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI

from app.core.config import get_settings

logger = logging.getLogger(__name__)

MSG_LLM_NO_DISPONIBLE = (
    "El asistente no está disponible en este momento. Inténtelo de nuevo más tarde."
)


class ErrorLLM(Exception):
    """El proveedor LLM no respondió o respondió con error."""


@dataclass(frozen=True)
class LlamadaHerramienta:
    id: str
    nombre: str
    argumentos: dict[str, Any]


@dataclass(frozen=True)
class RespuestaLLM:
    contenido: str | None
    llamadas: list[LlamadaHerramienta] = field(default_factory=list)
    tokens_entrada: int | None = None
    tokens_salida: int | None = None

    def como_mensaje(self) -> dict[str, Any]:
        """Mensaje `assistant` en el formato de la API de chat para devolverlo al LLM."""
        mensaje: dict[str, Any] = {"role": "assistant", "content": self.contenido or ""}
        if self.llamadas:
            mensaje["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {
                        "name": c.nombre,
                        "arguments": json.dumps(c.argumentos, ensure_ascii=False),
                    },
                }
                for c in self.llamadas
            ]
        return mensaje


def _sin_secretos(texto: str) -> str:
    """Quita API keys del mensaje antes de registrarlo (ia_consultas nunca guarda secretos)."""
    clave = get_settings().llm_api_key
    if clave:
        texto = texto.replace(clave, "[redactado]")
    return re.sub(r"sk-[A-Za-z0-9_.\-]{6,}", "[redactado]", texto)


def get_cliente() -> Any:
    """Cliente con la API de `openai` (`chat.completions.create`) según LLM_PROVIDER."""
    ajustes = get_settings()
    if ajustes.llm_provider == "mock":
        from app.services.llm.mock import ClienteMock  # respuestas deterministas, sin red

        return ClienteMock()
    if ajustes.llm_provider == "ollama":
        return OpenAI(
            base_url=f"{ajustes.ollama_base_url}/v1",
            api_key="ollama",
            timeout=ajustes.llm_timeout_s,
            max_retries=0,
        )
    return OpenAI(
        base_url=ajustes.llm_base_url,
        api_key=ajustes.llm_api_key,
        timeout=ajustes.llm_timeout_s,
        max_retries=0,
        default_headers={"HTTP-Referer": ajustes.app_url, "X-Title": "WMS IA"},
    )


def _argumentos(crudo: str | None) -> dict[str, Any]:
    try:
        valor = json.loads(crudo or "{}")
    except json.JSONDecodeError as error:
        raise ErrorLLM("El LLM envió argumentos de herramienta inválidos") from error
    if not isinstance(valor, dict):
        raise ErrorLLM("El LLM envió argumentos de herramienta inválidos")
    return valor


def _normalizar(respuesta: Any) -> RespuestaLLM:
    if not respuesta.choices:
        raise ErrorLLM("El LLM devolvió una respuesta vacía")
    mensaje = respuesta.choices[0].message
    llamadas = [
        LlamadaHerramienta(c.id, c.function.name, _argumentos(c.function.arguments))
        for c in (mensaje.tool_calls or [])
    ]
    uso = getattr(respuesta, "usage", None)
    return RespuestaLLM(
        contenido=mensaje.content,
        llamadas=llamadas,
        tokens_entrada=getattr(uso, "prompt_tokens", None),
        tokens_salida=getattr(uso, "completion_tokens", None),
    )


def completar(
    mensajes: list[dict[str, Any]],
    herramientas: list[dict[str, Any]] | None = None,
    *,
    respuesta_json: bool = False,
) -> RespuestaLLM:
    """Una vuelta del LLM con `temperature=0`. Lanza `ErrorLLM` ante cualquier fallo.

    `respuesta_json` pide al proveedor una respuesta en modo JSON (layout 3D).
    """
    ajustes = get_settings()
    parametros: dict[str, Any] = {
        "model": ajustes.llm_model,
        "messages": mensajes,
        "temperature": 0,
    }
    if herramientas:
        parametros["tools"] = herramientas
    if respuesta_json:
        parametros["response_format"] = {"type": "json_object"}
    try:
        return _normalizar(get_cliente().chat.completions.create(**parametros))
    except ErrorLLM:
        raise
    except Exception as error:  # red, timeout, 4xx/5xx del proveedor
        detalle = _sin_secretos(f"{type(error).__name__}: {error}")[:500]
        logger.warning("Fallo del LLM: %s", detalle)
        raise ErrorLLM(detalle) from error
