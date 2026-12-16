# IA generativa y servidor MCP (referencia para los PR 11 y 12)

La IA de la app nunca toca la base de datos directamente. Flujo: el usuario pregunta → la API
envía la pregunta al LLM junto con la lista de herramientas del servidor MCP `wms-mcp` → el LLM
pide ejecutar herramientas → la API las ejecuta a través de MCP (consultas de solo lectura) → el
LLM redacta la respuesta solo con esos datos.

## 1. Herramientas del servidor MCP (`backend/mcp_server/server.py`)

| Herramienta | Parámetros | Devuelve |
|---|---|---|
| `buscar_producto` | `texto` (nombre o SKU) | Productos con stock total, stock mínimo y cada ubicación con su cantidad y `nivel_id` (para el botón "Ver en 3D") |
| `productos_bajo_minimo` | ninguno | Lista con stock actual, mínimo y cantidad sugerida a reponer |
| `ocupacion_almacen` | `zona` (opcional) | % de ocupación total, por zona y niveles casi llenos (responde "¿qué zona está más llena?") |
| `movimientos_recientes` | `producto`, `ubicacion`, `dias` | Historial resumido |
| `candidatos_ubicacion` | `producto_id`, `cantidad` | Hasta 5 niveles donde caben el peso y el volumen, con puntaje, clase ABC y accesibilidad |
| `estructura_almacen` | ninguno | Medidas del almacén, entrada, zonas, pasillos, estantes y niveles con sus medidas y capacidades (insumo para generar el layout 3D) |

Esqueleto que el agente debe seguir:

```python
from mcp.server.fastmcp import FastMCP
from app.core.db import SessionLocal
from app.services import consultas_ia as q

mcp = FastMCP("wms-mcp")

@mcp.tool()
def buscar_producto(texto: str) -> list[dict]:
    """Busca productos por nombre o SKU y devuelve stock y ubicaciones exactas."""
    with SessionLocal() as db:
        return q.buscar_producto(db, texto)

@mcp.tool()
def candidatos_ubicacion(producto_id: int, cantidad: int) -> list[dict]:
    """Devuelve los mejores niveles donde cabe la cantidad, ordenados por puntaje."""
    with SessionLocal() as db:
        return q.candidatos_ubicacion(db, producto_id, cantidad)

# ... resto de herramientas

if __name__ == "__main__":
    mcp.run()  # stdio
```

## 2. Cómo la API usa el MCP (`app/services/asistente_ia.py`)

1. Abre una sesión MCP cliente con `stdio_client` que lanza `python -m mcp_server.server`.
2. `session.list_tools()` → convierte cada herramienta al formato de tool use de OpenAI que usa
   OpenRouter (`mcp_a_openai`, sección 4.F).
3. Llama al LLM con un prompt de sistema estricto (abajo) y la pregunta.
4. Mientras el LLM pida herramientas: `session.call_tool(nombre, args)` y devuelve el resultado al
   LLM (máximo 5 vueltas).
5. Guarda en `ia_consultas` la pregunta, las herramientas usadas y la respuesta (auditoría).

Prompt de sistema del asistente:

```
Eres el asistente del almacén. Responde en español, breve y concreto.
Usa SIEMPRE las herramientas para obtener datos; nunca inventes cantidades ni ubicaciones.
Si las herramientas no devuelven datos, di "No encontré ese producto en el inventario".
Muestra las ubicaciones como Zona › Pasillo › Estante › Nivel.
No puedes modificar el inventario: si te piden registrar un movimiento, indica la pantalla
Registrar movimiento.
```

Endpoint: `POST /api/v1/ia/consulta {"pregunta": "..."}` → `{"respuesta", "herramientas_usadas", "datos"}`.
Mostrar las herramientas usadas en el chat ("Consulté: buscar_producto") da transparencia.
Cuando la respuesta trae ubicaciones, devuelve también los `nivel_id` (botón "Ver en 3D").

## 3. Sugerencia de ubicación (la IA sugiere, el usuario confirma)

1. **Algoritmo determinista** en `candidatos_ubicacion`: filtra los niveles donde cabe el peso y el
   volumen, y calcula el puntaje = 0,5 × afinidad ABC + 0,3 × espacio libre + 0,2 × cercanía a
   ubicaciones del mismo producto. Los productos A van a accesibilidad 1–2 y los C a 4–5.
2. **LLM**: recibe los 5 candidatos y elige 3 con una justificación de una línea cada uno
   ("Producto de alta rotación; nivel 1 cerca del despacho; queda al 62 %"). Si el LLM falla, se
   muestran los 3 primeros del algoritmo (fallback).
3. **Usuario**: elige una y pulsa Confirmar → `POST /ia/sugerencias/{id}/confirmar` (crea el movimiento con
   `movimientos.sugerencia_id`; no existe `sugerido_por_ia`). También puede Ignorar (`/ignorar`);
   `ia_consultas.resultado_sugerencia` registra aceptada o ignorada (decisión de las specs, P-25).

Endpoint: `POST /api/v1/ia/sugerir-ubicacion {"producto_id", "cantidad"}`.

## 4. OpenRouter: configuración, cliente y bucle de tool calling

### D. Leer la configuración en el backend (`app/core/config.py`)

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")
    DATABASE_URL: str
    JWT_SECRET: str
    LLM_PROVIDER: str = "openrouter"          # openrouter | ollama | mock
    LLM_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    APP_URL: str = "http://localhost:5173"

settings = Settings()
```

### E. Cliente LLM (`app/services/llm/cliente.py`)

```python
from openai import OpenAI
from app.core.config import settings

def get_cliente():
    if settings.LLM_PROVIDER == "mock":
        from app.services.llm.mock import ClienteMock   # respuestas fijas para pruebas
        return ClienteMock()
    if settings.LLM_PROVIDER == "ollama":
        return OpenAI(base_url=f"{settings.OLLAMA_BASE_URL}/v1", api_key="ollama")
    return OpenAI(
        base_url=settings.LLM_BASE_URL,
        api_key=settings.LLM_API_KEY,
        default_headers={"HTTP-Referer": settings.APP_URL, "X-Title": "WMS IA"},
    )
```

Con `LLM_PROVIDER=mock`, el servicio usa un cliente falso que devuelve respuestas fijas. Lo usan
las pruebas y el CI, así nunca necesitan la key.

### F. Conectar OpenRouter con las herramientas MCP (`app/services/asistente_ia.py`)

```python
import json

def mcp_a_openai(tool) -> dict:
    return {"type": "function", "function": {
        "name": tool.name, "description": tool.description, "parameters": tool.inputSchema}}

async def responder(pregunta: str, session) -> dict:      # session = ClientSession MCP
    tools = [mcp_a_openai(t) for t in (await session.list_tools()).tools]
    mensajes = [{"role": "system", "content": PROMPT_SISTEMA},
                {"role": "user", "content": pregunta}]
    usadas = []
    for _ in range(5):                                       # máximo 5 vueltas
        r = get_cliente().chat.completions.create(
            model=settings.LLM_MODEL, messages=mensajes, tools=tools, temperature=0)
        msg = r.choices[0].message
        if not msg.tool_calls:
            return {"respuesta": msg.content, "herramientas_usadas": usadas}
        mensajes.append(msg.model_dump(exclude_none=True))
        for call in msg.tool_calls:
            res = await session.call_tool(call.function.name, json.loads(call.function.arguments))
            usadas.append(call.function.name)
            mensajes.append({"role": "tool", "tool_call_id": call.id,
                             "content": "\n".join(c.text for c in res.content if hasattr(c, "text"))})
    return {"respuesta": "No pude completar la consulta.", "herramientas_usadas": usadas}
```

`temperature=0` hace que las respuestas sean estables y reduce las invenciones. Agrega un
`try/except` alrededor de la llamada: si OpenRouter falla, devuelve un mensaje claro y, en la
sugerencia de ubicación, usa el fallback del algoritmo (sección 3).

## Ajustes respecto a esta referencia (decisión del director 2026-12-15)

Donde esta guía choca con `api.md` o `architecture.md`, mandan las specs aprobadas. Diferencias
aplicadas en el PR 11 (DIR-13, HU-23, HU-24):

| Esta referencia | Lo implementado |
|---|---|
| Endpoint `POST /api/v1/ia/consulta` con `{respuesta, herramientas_usadas, datos}` | `POST /api/v1/ia/chat` con `ChatIn` y `ChatOut {respuesta, herramientas_usadas: [{nombre, argumentos}], consulta_id, nivel_ids}`, para los 4 roles (consulta incluido). `nivel_ids` alimenta el botón "Ver en 3D" |
| Sesión MCP por `stdio_client` lanzando `python -m mcp_server.server` | MCP **dentro del proceso** con el transporte en memoria del SDK (ADR-03): `Client(mcp)`, una sesión por consulta. `python -m mcp_server` por stdio se conserva para depurar y para `claude mcp add` |
| SDK `FastMCP` (`mcp.server.fastmcp`) | `mcp` 2.x: `MCPServer` (`mcp.server.mcpserver`) |
| 6 herramientas (`buscar_producto`, `candidatos_ubicacion`, `ocupacion_almacen(zona)`, `movimientos_recientes(producto, ubicacion, dias)`, ...) | Las **9** de `api.md`, con sus nombres y parámetros exactos: `buscar_productos`, `stock_producto`, `productos_bajo_minimo`, `ocupacion_almacen`, `ocupacion_nivel`, `movimientos_recientes`, `rotacion_producto`, `niveles_disponibles`, `estructura_almacen`. No existe `candidatos_ubicacion`: el endpoint de sugerencia llega en el PR 12 sobre `niveles_disponibles` y `rotacion_producto` |
| Consultas en `app/services/consultas_ia.py` con `SessionLocal` | `consultas_ia.py` reutiliza `stock_service`, `dashboard_service`, `reportes_service`, `movimiento_service` y `ubicacion_service`; las herramientas abren su propia sesión de **solo lectura** (`mcp_server/db.py`): `MCP_DATABASE_URL` (rol `wms_lectura`) o, si está vacío, `DATABASE_URL`, con `SET TRANSACTION READ ONLY` en PostgreSQL |
| Cliente `get_cliente()` devuelto tal cual al servicio | `cliente.py` expone `completar(mensajes, herramientas)`, que llama al SDK, normaliza la respuesta y convierte cualquier fallo en `ErrorLLM`; añade `timeout = LLM_TIMEOUT_S` y no reintenta. El mock imita la API de `openai` y redacta solo con lo que devuelven las herramientas |
| `APP_URL` sin documentar | `APP_URL` en `config.py` y `.env.example` (cabecera `HTTP-Referer` de OpenRouter) |
| Prompt: "si te piden registrar un movimiento, indica la pantalla" | Se amplía a cualquier orden de modificar datos (AC-41): no puede ejecutar acciones y remite a la pantalla Registrar movimiento |
| Auditoría: pregunta, herramientas y respuesta | `ia_consultas` (`tipo = 'chat'`) con `herramientas = [{nombre, argumentos, ok, duracion_ms}]`, `estado` `ok`/`error`, proveedor, modelo, duración y tokens; también se registra el fallo del LLM |
| Sin límites | 20 consultas por minuto por usuario (`CHAT_LIMITE_POR_MINUTO`) -> 429; fallo o timeout del LLM -> 503 |
