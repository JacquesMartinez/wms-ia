"""Chat en lenguaje natural sobre el inventario (HU-23, HU-24; AC-38..AC-41, AC-72).

El LLM solo ve las herramientas del servidor MCP `wms-mcp` (solo lectura). El MCP corre dentro del
proceso con el transporte en memoria del SDK (ADR-03): una sesión cliente por consulta, sin
subproceso ni red. Cada consulta queda en `ia_consultas`, también cuando falla.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException
from mcp.client.client import Client
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ia_consulta import IaConsulta
from app.models.usuario import Usuario
from app.schemas.ia import ChatIn, ChatOut, HerramientaUsada
from app.services.llm import cliente
from app.services.llm.cliente import ErrorLLM
from mcp_server.server import mcp

logger = logging.getLogger(__name__)

MAX_VUELTAS = 5
MSG_LIMITE = "Demasiadas consultas; espere un momento"
MSG_NO_DISPONIBLE = "El asistente no está disponible en este momento. Inténtelo de nuevo más tarde."
MSG_INCOMPLETA = "No pude completar la consulta."
MSG_SIN_TEXTO = "No pude generar una respuesta."
MSG_HERRAMIENTA = "Error al ejecutar la herramienta"

PROMPT_SISTEMA = """\
Eres el asistente del almacén. Responde en español, breve y concreto.
Usa SIEMPRE las herramientas para obtener datos; nunca inventes cantidades ni ubicaciones.
Si las herramientas no devuelven datos, di "No encontré ese producto en el inventario".
Muestra las ubicaciones como Zona › Pasillo › Estante › Nivel.
No puedes ejecutar acciones ni modificar datos (eliminar, registrar, mover): si te lo piden, \
explica que no puedes hacerlo desde el chat e indica la pantalla Registrar movimiento."""


@dataclass
class Resultado:
    respuesta: str = ""
    herramientas: list[dict[str, Any]] = field(default_factory=list)
    nivel_ids: list[int] = field(default_factory=list)
    tokens_entrada: int | None = None
    tokens_salida: int | None = None


def mcp_a_openai(herramienta: Any) -> dict[str, Any]:
    """Herramienta MCP -> formato de tool use de OpenAI/OpenRouter."""
    return {
        "type": "function",
        "function": {
            "name": herramienta.name,
            "description": herramienta.description or "",
            "parameters": herramienta.input_schema,
        },
    }


def datos_de_llamada(resultado: Any) -> Any:
    """Contenido JSON de un `CallToolResult`: structured_content, o el texto de sus bloques."""
    estructurado = resultado.structured_content
    if estructurado is not None:
        return estructurado.get("result") if set(estructurado) == {"result"} else estructurado
    textos = [b.text for b in resultado.content if hasattr(b, "text")]
    if not textos:
        return []
    return json.loads(textos[0]) if len(textos) == 1 else [json.loads(t) for t in textos]


def niveles_en(datos: Any) -> list[int]:
    """`nivel_id` que aparecen en un resultado, en orden y sin repetir (botón "Ver en 3D")."""
    if isinstance(datos, dict):
        encontrados = [datos["nivel_id"]] if isinstance(datos.get("nivel_id"), int) else []
        return encontrados + [n for v in datos.values() for n in niveles_en(v)]
    if isinstance(datos, list):
        return [n for v in datos for n in niveles_en(v)]
    return []


async def _ejecutar(
    sesion: Client, llamada: cliente.LlamadaHerramienta, resultado: Resultado
) -> str:
    """Ejecuta una herramienta por MCP, la registra para la auditoría y devuelve su texto."""
    inicio = time.perf_counter()
    ok, texto, detalle = True, "", ""
    try:
        respuesta = await sesion.call_tool(llamada.nombre, llamada.argumentos)
        if respuesta.is_error:
            ok = False
            detalle = " ".join(getattr(b, "text", "") for b in respuesta.content)
            texto = MSG_HERRAMIENTA  # el detalle técnico no sale hacia el proveedor externo
        else:
            datos = datos_de_llamada(respuesta)
            texto = json.dumps(datos, ensure_ascii=False)
            for nivel in niveles_en(datos):
                if nivel not in resultado.nivel_ids:
                    resultado.nivel_ids.append(nivel)
    except Exception as error:  # noqa: BLE001 - el LLM recibe el fallo y puede reintentar
        logger.warning("Fallo la herramienta %s: %s", llamada.nombre, error)
        ok, texto, detalle = False, MSG_HERRAMIENTA, f"{type(error).__name__}: {error}"
    registro = {
        "nombre": llamada.nombre,
        "argumentos": llamada.argumentos,
        "ok": ok,
        "duracion_ms": int((time.perf_counter() - inicio) * 1000),
    }
    if not ok:
        registro["error"] = detalle[:500]  # solo en ia_consultas
    resultado.herramientas.append(registro)
    return texto


def _mensajes(datos: ChatIn) -> list[dict[str, Any]]:
    historial = [
        {"role": "user" if m.rol == "usuario" else "assistant", "content": m.texto}
        for m in datos.historial
    ]
    return [
        {"role": "system", "content": PROMPT_SISTEMA},
        *historial,
        {"role": "user", "content": datos.pregunta},
    ]


async def _bucle(datos: ChatIn, resultado: Resultado) -> None:
    """Hasta MAX_VUELTAS de tool calling. El fallo se relanza fuera de la sesión MCP."""
    fallo: Exception | None = None
    async with Client(mcp) as sesion:
        try:
            herramientas = [mcp_a_openai(t) for t in (await sesion.list_tools()).tools]
            mensajes = _mensajes(datos)
            resultado.respuesta = MSG_INCOMPLETA
            for _ in range(MAX_VUELTAS):
                vuelta = cliente.completar(mensajes, herramientas)
                resultado.tokens_entrada = (resultado.tokens_entrada or 0) + (
                    vuelta.tokens_entrada or 0
                )
                resultado.tokens_salida = (resultado.tokens_salida or 0) + (
                    vuelta.tokens_salida or 0
                )
                if not vuelta.llamadas:
                    resultado.respuesta = (vuelta.contenido or "").strip() or MSG_SIN_TEXTO
                    break
                mensajes.append(vuelta.como_mensaje())
                for llamada in vuelta.llamadas:
                    texto = await _ejecutar(sesion, llamada, resultado)
                    mensajes.append({"role": "tool", "tool_call_id": llamada.id, "content": texto})
        except Exception as error:  # noqa: BLE001 - se relanza al salir del `async with` (anyio agrupa errores)
            fallo = error
    if fallo is not None:
        raise fallo


def verificar_limite(db: Session, usuario: Usuario) -> None:
    """429 si el usuario ya hizo CHAT_LIMITE_POR_MINUTO consultas en el último minuto."""
    desde = datetime.now(UTC) - timedelta(minutes=1)
    consultas = db.scalar(
        select(func.count())
        .select_from(IaConsulta)
        .where(
            IaConsulta.usuario_id == usuario.id,
            IaConsulta.tipo == "chat",
            IaConsulta.creado_en >= desde,
        )
    )
    if (consultas or 0) >= get_settings().chat_limite_por_minuto:
        raise HTTPException(status_code=429, detail=MSG_LIMITE)


def _registrar(
    db: Session,
    usuario: Usuario,
    pregunta: str,
    resultado: Resultado,
    inicio: float,
    error: str | None,
) -> IaConsulta:
    ajustes = get_settings()
    fila = IaConsulta(
        usuario_id=usuario.id,
        tipo="chat",
        pregunta=pregunta,
        respuesta=None if error else resultado.respuesta,
        herramientas=resultado.herramientas,
        proveedor=ajustes.llm_provider,
        modelo=ajustes.llm_model[:100] or None,
        estado="error" if error else "ok",
        error=error,
        duracion_ms=int((time.perf_counter() - inicio) * 1000),
        tokens_entrada=resultado.tokens_entrada,
        tokens_salida=resultado.tokens_salida,
    )
    db.add(fila)
    db.commit()
    return fila


def chat(db: Session, usuario: Usuario, datos: ChatIn) -> ChatOut:
    """Responde con datos reales vía MCP; 429 por exceso de consultas, 503 si falla el LLM."""
    verificar_limite(db, usuario)
    inicio = time.perf_counter()
    resultado = Resultado()
    try:
        asyncio.run(_bucle(datos, resultado))
    except Exception as error:
        detalle = str(error) if isinstance(error, ErrorLLM) else f"{type(error).__name__}"
        if not isinstance(error, ErrorLLM):
            logger.exception("Fallo inesperado del asistente")
        _registrar(db, usuario, datos.pregunta, resultado, inicio, detalle)
        raise HTTPException(status_code=503, detail=MSG_NO_DISPONIBLE) from error
    fila = _registrar(db, usuario, datos.pregunta, resultado, inicio, None)
    return ChatOut(
        respuesta=resultado.respuesta,
        herramientas_usadas=[
            HerramientaUsada(nombre=h["nombre"], argumentos=h["argumentos"])
            for h in resultado.herramientas
        ],
        consulta_id=fila.id,
        nivel_ids=resultado.nivel_ids,
    )
