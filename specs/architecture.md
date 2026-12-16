# Arquitectura del WMS IA

Objetivo de diseño: un MVP entregable en 2 días, **simple, seguro y fácil de probar**.
Documentos relacionados: `specs/data-model.md`, `specs/api.md`, `specs/business-rules.md`,
diagrama original en `docs/diagrams/arquitectura-original.mmd` (no se borra nunca).

## 1. Componentes

| Componente | Tecnología | Responsabilidad |
|---|---|---|
| **wms-web** | React 19 + Vite + TypeScript + Tailwind, React Router, TanStack Query, Recharts, three.js / @react-three/fiber / drei; servido por **nginx** | UI por rol, dashboard, reportes, chat, vista 3D. nginx sirve el build estático y hace **proxy de `/api/`** hacia wms-api (mismo origen, sin CORS). |
| **wms-api** | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, pyjwt, passlib[bcrypt], openpyxl, reportlab | API REST `/api/v1`, reglas de negocio, auth/roles, reportes, SSE, orquestación de IA. Un solo proceso uvicorn (1 worker). |
| **Servidor MCP** | SDK `mcp` 2.x (`MCPServer`, antes `FastMCP`), paquete `backend/mcp_server` | Herramientas de **solo lectura** sobre la BD. Corre **dentro del proceso** de wms-api con transporte en memoria (ADR-03); también se puede lanzar por stdio (`python -m mcp_server`) para depurar con MCP Inspector. |
| **Cliente LLM** | SDK `openai` apuntando a OpenRouter (`LLM_BASE_URL`, `LLM_MODEL`) | Único punto de acceso al LLM: `app/services/llm/cliente.py`. Con `LLM_PROVIDER=mock` usa un LLM simulado determinista (pruebas y CI, sin red). |
| **OpenRouter** | Servicio externo | Inferencia del LLM (function calling). Solo recibe preguntas y resultados de herramientas; nunca credenciales de BD. |
| **wms-db** | PostgreSQL 16 | Datos de negocio. Dos roles: `wms_app` (lectura/escritura, para la API) y `wms_lectura` (solo `SELECT`, para MCP). |

```mermaid
flowchart LR
    U[Navegador] -->|HTTPS| WEB[wms-web<br/>nginx + React]
    WEB -->|/api/ proxy| API[wms-api<br/>FastAPI]
    API -->|SQL ORM rol wms_app| DB[(wms-db<br/>PostgreSQL 16)]
    API --> MCP[mcp_server<br/>FastMCP en proceso]
    MCP -->|solo SELECT rol wms_lectura| DB
    API --> LLM[llm/cliente.py]
    LLM -->|HTTPS| OR[OpenRouter]
```

## 2. Capas del backend

```
backend/app/
  main.py          crea la app, registra routers con prefijo /api/v1 y manejadores de error (sin lifespan)
  core/            config (pydantic-settings), seguridad (JWT, bcrypt), db (engines, sesiones), errores,
                   cantidades, eventos.py (publicador síncrono) y bus_sse.py (cola por cliente SSE)
  deps/            auth.py: get_db, get_usuario_actual, require_roles(*roles), bloquear_escritura_consulta
  models/          SQLAlchemy 2 (Mapped[]), un archivo por entidad
  schemas/         Pydantic v2: <Entidad>Create / Update / Out, layout.py, ruta.py, estado.py
  routers/         delgados: validan entrada (schemas), aplican rol (deps), llaman a un servicio, devuelven Out
  services/        reglas de negocio y transacciones
    movimiento_service.py   capacidad_service.py   ocupacion_service.py   dashboard_service.py (alertas)
    reportes_service.py     reportes_export.py     sugerencia_service.py  asistente_ia.py (chat)
    consultas_ia.py         layout_service.py      layout_validacion.py   layout_generador.py
    ruta_service.py         busqueda_service.py    estado_service.py      configuracion_service.py
    stock_service.py        producto_service.py    ubicacion_service.py   almacen_service.py
    llm/cliente.py          llm/mock.py
backend/mcp_server/
  server.py        instancia MCPServer (SDK mcp 2.x) y registra las 9 herramientas; db.py sesión de solo lectura
  __main__.py      arranque por stdio para depuración
```

Reglas: los routers no contienen lógica ni consultas; los servicios no conocen HTTP salvo para
lanzar `HTTPException` con mensaje en español; funciones < 40 líneas; type hints en todo.

### Flujo de una petición de escritura (ejemplo: SALIDA)

```mermaid
sequenceDiagram
    participant W as wms-web
    participant R as routers/movimientos
    participant D as deps
    participant S as movimiento_service
    participant DB as PostgreSQL
    participant E as eventos_service
    W->>R: POST /api/v1/movimientos {tipo: SALIDA, ...} + Bearer JWT
    R->>D: get_usuario_actual (decodifica JWT, recarga usuario, activo?)
    D->>D: require_roles(admin, supervisor, operario) / guardia consulta
    R->>S: registrar(db, SalidaCreate, usuario)
    S->>DB: BEGIN, SELECT inventario ... FOR UPDATE
    S->>S: RN-01 disponible >= cantidad (si no, 400)
    S->>DB: UPDATE inventario, INSERT movimientos (usuario_id, fecha now())
    S->>DB: COMMIT
    S->>E: publicar("inventario", niveles) y "alerta_stock" si cruza el mínimo
    R-->>W: 201 MovimientoOut
```

Concurrencia: toda escritura de inventario va en una transacción con `SELECT ... FOR UPDATE` de
las filas de `inventario` y de los `niveles` destino (RN-03), bloqueando en orden ascendente de id.

**Orden de bloqueo global (evita interbloqueos y cálculos de capacidad con datos viejos).** Toda
transacción que escriba inventario o cambie lo que determina la carga de un nivel bloquea siempre en
este orden: 1) fila del **producto**, 2) filas de **inventario**, 3) filas de **niveles**; dentro de
cada tipo, por `id` ascendente. `producto_service.actualizar` (peso, medidas, AC-60) toma el producto
con `FOR UPDATE`. `movimiento_service` (PR de movimientos) debe seguir el mismo orden y tomar la fila
del producto: `FOR UPDATE` en ENTRADA, SALIDA y AJUSTE (cambian el stock total; así dos movimientos
del mismo producto se serializan y `alerta_stock` se publica exactamente una vez al cruzar el
umbral, RN-06) y `FOR SHARE` en TRASLADO (el total no cambia), para que ninguno calcule la
capacidad con un peso o volumen anteriores a un cambio concurrente. En un traslado con varios
niveles o productos se ordenan por id antes de bloquear. `ubicacion_service` (capacidades) bloquea
solo el nivel.
Los `niveles` se bloquean con `FOR NO KEY UPDATE` (`with_for_update(key_share=True)`), no con `FOR
UPDATE`: insertar en `inventario` toma un `FOR KEY SHARE` del nivel por la FK, y con `FOR UPDATE` dos
entradas simultáneas al mismo nivel se interbloquean. `FOR NO KEY UPDATE` choca consigo mismo, así que
la capacidad (RN-03) se sigue comprobando de una en una. Excepción: eliminar un nivel usa `FOR UPDATE`
desde el principio, porque el `DELETE` lo exige y subir de un bloqueo a otro también interbloquea.

## 3. Flujos de IA

Principio: **el LLM nunca genera ni ejecuta SQL**. Solo elige herramientas MCP de lectura con
parámetros tipados; el backend las ejecuta y valida todo lo que el LLM devuelve.

### 3.1 Consulta en lenguaje natural (chat)

```mermaid
sequenceDiagram
    participant W as wms-web
    participant C as asistente_ia
    participant L as llm/cliente.py
    participant OR as OpenRouter (o mock)
    participant M as mcp_server (en proceso)
    participant DB as PostgreSQL (solo lectura)
    W->>C: POST /api/v1/ia/chat {pregunta}
    C->>M: list_tools()
    C->>L: completar(system + pregunta, tools)
    L->>OR: chat.completions (function calling)
    OR-->>L: tool_call stock_producto(sku="FIL-001")
    C->>C: herramienta en lista blanca y argumentos válidos
    C->>M: call_tool("stock_producto", {...})
    M->>DB: SELECT (transacción READ ONLY)
    DB-->>M: filas
    M-->>C: JSON
    C->>L: completar(... + resultado de la herramienta)
    L->>OR: chat.completions
    OR-->>L: respuesta final en español
    C->>DB: INSERT ia_consultas (auditoría, conexión de la app)
    C-->>W: 200 {respuesta, herramientas_usadas}
```

- Máximo 5 rondas de herramientas por pregunta; resultado de cada herramienta truncado a 8 KB;
  timeout total 30 s. Si el LLM falla o vence el timeout: `503` en español y se registra
  `estado=error` (AC-39); el resto del sistema no depende del LLM.
- Prompt de sistema: responder solo con datos de herramientas; si una herramienta devuelve vacío,
  decir que no hay información (AC-39); no ejecutar acciones: si piden modificar datos, explicar que
  debe hacerse desde la pantalla correspondiente (AC-41); responder en español.
- Inyección de instrucciones: los textos de la BD (nombres de producto) llegan como datos de
  herramientas; el impacto queda acotado porque ninguna herramienta escribe.
- `LLM_PROVIDER=mock`: `llm/mock.py` detecta la intención por palabras clave, emite el `tool_call`
  correspondiente y redacta la respuesta con el resultado; permite probar AC-38 sin red (AC-40).

### 3.2 Sugerencia y confirmación de ubicación (RN-07)

```mermaid
sequenceDiagram
    participant W as wms-web
    participant S as sugerencia_service
    participant M as mcp_server
    participant L as llm/cliente.py
    participant MS as movimiento_service
    W->>S: POST /ia/sugerir-ubicacion {producto_id, cantidad}
    S->>M: niveles_disponibles(producto, cantidad) y rotacion_producto(producto)
    S->>L: rankea candidatos y justifica (JSON estricto)
    L-->>S: [{nivel_id, justificacion}]
    S->>S: descarta nivel_id fuera de candidatos, y si falla el LLM usa el ranking determinista
    S->>S: INSERT sugerencias_ubicacion (pendiente). Sin cambios de stock
    S-->>W: 201 propuestas (o [] + "No hay ubicaciones...")
    Note over W: El usuario revisa (también resaltadas en 3D)
    W->>S: POST /ia/sugerencias/{id}/confirmar {nivel_id}
    S->>MS: registrar ENTRADA/TRASLADO (RN-01, RN-03, RN-05) con usuario que confirma
    S->>S: sugerencia confirmada (misma transacción)
    S-->>W: 201 MovimientoOut
    Note over W,S: O bien POST /ia/sugerencias/{id}/ignorar -> estado ignorada, sin movimiento
```

Desenlace (P-25): `ia_consultas.resultado_sugerencia` pasa de `pendiente` a `aceptada` (al
confirmar) o `ignorada` (al ignorar), en la misma transacción que `sugerencias_ubicacion.estado`.

Nota de implementación: `sugerencia_service` no abre una sesión MCP; llama directamente a
`consultas_ia.py`, las mismas funciones que envuelven las herramientas `niveles_disponibles` y
`rotacion_producto`, así que candidatos y ranking son idénticos a los del MCP. Solo `POST /ia/chat`
pasa por una sesión MCP en memoria. Lo mismo vale para `estructura_almacen` en la propuesta del
layout (3.3).

Ranking determinista (respaldo y criterio que se pide al LLM): clase de rotación A -> niveles con
menor `distancia_entrada_m` y más bajos; productos pesados -> niveles bajos; menor
`ocupacion_resultante_pct` como desempate. Los candidatos siempre los filtra el servidor por
capacidad (AC-35), así que el LLM no puede proponer un nivel inviable ni inventar uno (AC-37).

### 3.3 Propuesta y publicación del layout 3D (RN-09, RN-10)

```mermaid
flowchart TD
    A[Admin: POST /almacen/layout/propuesta] --> B{¿Existe borrador?}
    B -- sí --> X[409: publique o descarte el actual]
    B -- no --> C[MCP estructura_almacen]
    C --> D[LLM genera layout JSON]
    D --> E{Pydantic + validar_layout RN-10}
    E -- errores --> F[Reintento 1 vez enviando los errores]
    F --> G{¿Válido?}
    G -- no --> H[Generador determinista en grilla]
    G -- sí --> I[Guardar borrador: origen ia]
    E -- ok --> I
    H --> J[Guardar borrador: origen determinista, valido y errores]
    I --> K[Admin revisa en 3D y edita si quiere: PUT borrador]
    J --> K
    K --> L[POST borrador/publicar]
    L --> M{validar_layout de nuevo}
    M -- errores --> N[422 con detalle; publicada sin cambios]
    M -- ok --> O[Transacción: publicada -> archivado, borrador -> publicado]
    O --> P[SSE event layout; clientes recargan GET /almacen/layout]
```

- Datos de entrada (P-13): el admin registra jerarquía, medidas y entrada del almacén; la IA
  propone x, z y rotación en el borrador; el admin revisa o edita (PUT borrador) antes de publicar.
- La escena se dibuja **solo** desde `GET /api/v1/almacen/layout`; la ocupación desde
  `GET /almacen/estado`; nada se inventa en el cliente (AC-42, AC-43). Puede no haber ninguna
  publicada (P-03): la API responde 200 `{publicado: false, layout: null, mensaje}` y el frontend
  muestra el mensaje como aviso, sin `<Canvas>` ni rutas (AC-42, AC-74; ADR-15).
- Al publicar, la anterior pasa a `archivado`: solo lectura y visible solo para el admin; no se
  restaura (P-04).
- Advertencias no bloqueantes (P-15): estante sin pasillo y pasillo más angosto que
  `configuracion.ancho_min_pasillo_m` (2,5 m por defecto, configurable, P-20).
- Aviso de desactualizado (AC-55, P-17, P-22): cambia el conjunto de niveles activos o el
  `estructura_hash` (zonas, pasillos, estantes y niveles con sus medidas, más medidas y entrada del
  almacén; sin inventario). El admin ve `"Layout desactualizado: genera uno nuevo"`
  (`GET /almacen/layout/sincronizacion`).
- Versiones (P-23): `GET /almacen/layout/versiones` y `GET /almacen/layout/{id}` en solo lectura.
- Ruta más corta (`ruta_service.py`, P-14): grilla de 0,5 m; transitables = rectángulos de pasillo
  + franja libre desde la entrada; celdas bajo estantes bloqueadas; A* desde la entrada (o "estoy
  aquí") hasta la celda de pasillo frente al estante; devuelve `[[x, z], ...]`. Sin camino:
  200 `{encontrada: false, motivo: "sin_camino", mensaje: "No se encontró una ruta por los pasillos"}`
  y el frontend resalta la ubicación sin ruta y muestra el aviso (AC-67; ADR-15).

### 3.4 Actualización en vivo (SSE, con polling de respaldo)

`eventos_service` es un publicador en memoria (`asyncio.Queue` por suscriptor). `movimiento_service`
publica tras el COMMIT; `GET /almacen/eventos` entrega `text/event-stream` con ping cada 25 s.
El frontend usa `fetch` con streaming (para enviar `Authorization`) y, al recibir `inventario`,
invalida la query del estado: menos de 5 s (AC-48). nginx: `proxy_buffering off` y
`proxy_read_timeout 1h` en `/api/v1/almacen/eventos`.

Reconexión: si la conexión se corta, el cliente reintenta con espera creciente (1 s, 2 s,
5 s, 10 s, máx. 30 s) y, al reconectar, pide **una sola vez** el estado completo (`GET /almacen/estado`)
para recuperar los eventos perdidos (AC-63). El estado trae `layout_version`: si coincide con la
versión dibujada solo se actualizan colores y contenido, sin reconstruir la escena (AC-75); si
difiere se recarga el layout, igual que con `event: layout` (AC-76).

Respaldo (P-21, reemplaza P-02): mientras SSE no está disponible o falla (error del `fetch`,
respuesta distinta de 200 o conexión caída sin reconectar), el hook `useEventosAlmacen` expone
`conectado = false` y la query `almacen-estado` usa `refetchInterval: conectado ? false : 3000`.
Al reconectar SSE, el polling se apaga. Con SSE conectado no hay polling.

## 4. Seguridad

- **Autenticación**: JWT HS256 firmado con `JWT_SECRET` (mín. 32 bytes, variable de entorno),
  expira a las 8 h. Contraseñas con bcrypt (passlib; fijar `bcrypt==4.0.1` por compatibilidad con
  passlib). Mensaje de login único para usuario inexistente, inactivo o contraseña errónea.
- **Autorización**: `require_roles` por endpoint según la matriz de `specs/api.md` + guardia global
  que bloquea escrituras del rol consulta (RN-08). El rol se lee de la BD en cada petición.
- **IA**: el LLM solo invoca herramientas MCP de lectura con parámetros tipados (lista blanca en
  `asistente_ia`); las herramientas usan una conexión con rol `wms_lectura` (solo `SELECT`) y
  `default_transaction_read_only=on`. Ninguna herramienta acepta SQL (AC-40). Todo acceso al LLM
  pasa por `llm/cliente.py`. Límite de 20 consultas de chat por minuto por usuario.
- **Datos**: movimientos inmutables (sin rutas de edición + listener ORM + trigger PG, RN-04).
- **Secretos**: `.env` nunca se versiona (`.gitignore`); `.env.example` documenta variables sin
  valores reales. En Easypanel los secretos se cargan como variables de entorno del servicio. Los
  logs y `ia_consultas` nunca registran la API key ni cabeceras `Authorization`.
- **Transporte**: HTTPS terminado por Easypanel (Let's Encrypt). wms-api y wms-db sin dominio
  público (solo red interna).
- **Validación**: Pydantic en toda entrada; `tamano` de página y longitud de pregunta acotados.

## 5. Despliegue (Docker + Easypanel en VPS Contabo)

```
Proyecto Easypanel "wms"
  wms-db   PostgreSQL 16 (plantilla de Easypanel), volumen persistente, sin dominio público
  wms-api  App desde el repo (backend/Dockerfile): python:3.12-slim, usuario no root,
           entrypoint: alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
           comprobación manual con GET /api/v1/salud (la imagen no declara healthcheck);
           dominio opcional, solo para publicar /docs
  wms-web  App desde el repo (frontend/Dockerfile): build Vite -> nginx:alpine puerto 80,
           proxy /api/ -> http://<host interno de wms-api>:8000; dominio público con HTTPS
```

Variables de entorno (documentadas en `.env.example`, sin valores reales):
`ENTORNO=desarrollo|pruebas|produccion` (en `produccion` la API no arranca con `JWT_SECRET` por defecto o < 32 bytes; en desarrollo solo avisa en el log), `DATABASE_URL` (rol `wms_app`), `MCP_DATABASE_URL` (rol `wms_lectura`), `JWT_SECRET`,
`JWT_EXPIRA_MIN=480`, `LLM_PROVIDER=openrouter|ollama|mock`, `LLM_BASE_URL=https://openrouter.ai/api/v1`,
`LLM_MODEL`, `LLM_API_KEY`, `LLM_TIMEOUT_S=30`, `CHAT_LIMITE_POR_MINUTO=20`, `LOG_LEVEL`.
`ZONA_HORARIA=America/Panama` (zona IANA del almacén: fija dónde empieza el día de `movimientos_hoy`; las fechas siguen en UTC; requiere el paquete `tzdata`),
`CORS_ORIGINS` (orígenes permitidos separados por coma, sin `*`; en producción el dominio del
frontend, aunque con el proxy de nginx las llamadas son del mismo origen) y `OLLAMA_BASE_URL`
(solo con `LLM_PROVIDER=ollama`, desarrollo local).
El rol `wms_lectura` **no** se crea en una migración: se crea una vez con el script
`backend/scripts/crear_rol_wms_lectura.sql`, que recibe la contraseña por parámetro (nunca va en el
repositorio):
`psql -U wms -d wms -v clave="'<contraseña>'" -f backend/scripts/crear_rol_wms_lectura.sql`
(en Docker: `docker exec -i <contenedor-db> psql -U wms -d wms -v clave="'<contraseña>'" < backend/scripts/crear_rol_wms_lectura.sql`).
Da `CONNECT`, `USAGE` y `SELECT` sobre las tablas actuales y futuras, y
`default_transaction_read_only = on`. Luego se define `MCP_DATABASE_URL=postgresql+psycopg://wms_lectura:<contraseña>@<host>:5432/wms`.
Si `MCP_DATABASE_URL` está vacío, el MCP usa `DATABASE_URL` (desarrollo y pruebas); en cualquier caso cada
herramienta abre una sesión cuya transacción empieza con `SET TRANSACTION READ ONLY` (PostgreSQL) y nunca
confirma. `APP_URL` (URL pública de la app) viaja a OpenRouter en la cabecera `HTTP-Referer`.

Local: `docker compose up --build` levanta `db`, `api` y `web` con la misma topología.
Datos demo: `python -m app.seed` (manual, idempotente y reanudable; usuarios demo en README y data-model.md). `--volumen` es solo para una BD de rendimiento (no cabe en el almacén ni admite layout publicado). Respaldo: backups programados de Easypanel para
wms-db (`pg_dump` diario).

Despliegue: Easypanel reconstruye la app al hacer push a `main` (solo el humano hace merge). Las
migraciones corren al arrancar wms-api; si fallan, el contenedor no arranca y queda la versión
anterior.

## 6. Estrategia de pruebas

| Nivel | Qué | Herramienta |
|---|---|---|
| Unitarias de servicio | RN-01..RN-12 directamente en `services/` (incluye `validar_layout`, `color_ocupacion`, A*, cantidad sugerida) | pytest, SQLite en memoria |
| Integración API | cada endpoint: caso feliz, 422, regla de negocio (400/409), 403 por rol | pytest + httpx `TestClient`, fixture `token(rol)` |
| Permisos | recorrido exhaustivo de la matriz rol x endpoint (AC-05) | `tests/test_permisos.py` parametrizado desde una tabla única |
| MCP | listar herramientas = conjunto de api.md, sin parámetros SQL, cada herramienta contra la BD de prueba | `tests/test_mcp_server.py` (transporte en memoria) |
| IA | chat y sugerencias con `LLM_PROVIDER=mock`: se llamó la herramienta correcta, respuesta con datos reales, sin datos inventados, error 503 simulado | `tests/test_asistente_ia.py`, `tests/test_sugerencia.py` |
| Concurrencia | RN-01, RN-03, RN-12, trigger de inmutabilidad y bloqueos sobre el esquema de `alembic upgrade head` | `tests/test_concurrencia_pg.py` (PostgreSQL, `TEST_PG_URL`) |
| Frontend | páginas por rol, mensajes de error, visor 3D monta un mesh por nivel del layout de prueba, mapeo de colores | Vitest + Testing Library |
| Rendimiento (manual, antes de la demo) | AC-29, AC-33, AC-44, AC-48, AC-49 con `seed --volumen` | scripts + cronómetro / DevTools |

Limitaciones conocidas de SQLite: no prueba el trigger de inmutabilidad, `FOR UPDATE`, el índice
trigram ni el rol de solo lectura. Mitigación: el CI levanta un servicio PostgreSQL 16 y
`tests/test_concurrencia_pg.py` corre ahí (se salta si falta `TEST_PG_URL`). Plan completo en
`specs/plan-pruebas.md`. CI siempre con `LLM_PROVIDER=mock` y sin secretos.

## 7. Decisiones de arquitectura (mini-ADR)

### ADR-01 Monolito modular
- **Contexto**: 2 días, un equipo pequeño, un solo almacén.
- **Decisión**: un servicio FastAPI con módulos por dominio; el servidor MCP es un paquete del mismo
  backend.
- **Alternativas descartadas**: microservicios (inventario, IA, 3D) -> más despliegue y red sin
  beneficio a esta escala.
- **Consecuencias**: un solo despliegue y una sola transacción para reglas que cruzan módulos;
  escalar horizontalmente requeriría revisar SSE (ADR-05).

### ADR-02 Movimientos inmutables + `inventario` como proyección
- **Contexto**: RN-04 exige historial inmutable; AC-29 pide búsquedas < 2 s y RN-03 necesita la
  carga por nivel en cada movimiento.
- **Decisión**: `movimientos` solo INSERT; `inventario` guarda el saldo por (producto, nivel) y se
  actualiza en la misma transacción.
- **Alternativas descartadas**: calcular el stock sumando movimientos en cada consulta (lento con
  50 000 movimientos, complica `FOR UPDATE`); event sourcing completo (excesivo).
- **Consecuencias**: hay que garantizar el invariante (prueba de consistencia y comando de
  verificación); solo `movimiento_service` escribe en `inventario`.

### ADR-03 MCP en proceso con transporte en memoria y conexión de solo lectura
- **Contexto**: el LLM solo debe acceder a datos por MCP de lectura; las pruebas usan SQLite en
  memoria (un subproceso no vería esa BD).
- **Decisión**: wms-api crea la sesión cliente MCP contra la instancia FastMCP en el mismo proceso
  (transporte en memoria del SDK `mcp`, `mcp.shared.memory`), en el `lifespan`. Las herramientas
  usan un engine propio con `MCP_DATABASE_URL` (rol `wms_lectura`, transacciones READ ONLY). Se
  mantiene `python -m mcp_server` por stdio para depurar.
- **Alternativas descartadas**: subproceso stdio por petición (latencia ~1 s, no ve la BD de
  pruebas); contenedor MCP aparte por HTTP (otro servicio que desplegar y proteger).
- **Implementación (PR 11)**: el SDK instalado es `mcp` 2.x, donde `FastMCP` pasó a `MCPServer`
  (`mcp.server.mcpserver`) y el cliente en memoria es `mcp.client.client.Client(servidor)`. El servidor se
  define a nivel de módulo (`mcp_server/server.py`) y `asistente_ia` abre una sesión cliente **por
  consulta** (perezosa, sin `lifespan`: es un apretón de manos en memoria, sin subproceso ni red).
- **Consecuencias**: sigue siendo protocolo MCP real (`list_tools`/`call_tool`) y es trivial de
  probar. Riesgo: si la API de memoria del SDK cambia, el respaldo es stdio con un subproceso
  persistente iniciado en el `lifespan`.

### ADR-04 Sugerencias: candidatos del servidor + ranking del LLM + respaldo determinista
- **Contexto**: AC-35/AC-37 exigen que ninguna sugerencia viole RN-03 ni sea inventada.
- **Decisión**: el servidor calcula candidatos viables (`niveles_disponibles`); el LLM solo ordena y
  justifica; el servidor descarta lo que no esté en los candidatos; si el LLM falla, ranking
  determinista (`fuente = determinista`).
- **Alternativas descartadas**: LLM libre sobre toda la estructura (puede alucinar niveles o
  ignorar capacidad); solo heurística sin LLM (no cumple el objetivo de IA generativa).
- **Consecuencias**: la funcionalidad sigue operando sin LLM; las pruebas con mock son estables.

### ADR-05 SSE para actualizaciones del 3D, con polling solo de respaldo (actualizada 2026-12-15, P-21)
- **Contexto**: AC-48: < 5 s, por SSE o WebSocket. El 2026-12-14 (P-02) se prohibió el polling; el
  2026-12-15 el director lo admite solo como respaldo para que el 3D no se congele si un proxy o la
  red cortan SSE (HU-30).
- **Decisión**: SSE unidireccional con publicador en memoria; 1 worker de uvicorn. Si SSE no está
  disponible o falla, la query del estado hace polling cada 3 s hasta que SSE reconecte.
- **Alternativas descartadas**: WebSocket (bidireccional innecesario, más código); polling como
  mecanismo principal (más carga y latencia de hasta 3 s en todos los clientes); PostgreSQL
  LISTEN/NOTIFY (necesario solo con varios workers).
- **Consecuencias**: con más de un worker o réplica hay que pasar a LISTEN/NOTIFY. El cliente usa
  `fetch` con streaming porque `EventSource` no envía `Authorization`, y por eso implementa él
  mismo la reconexión (resincronización única al reconectar) y el cambio a polling de respaldo;
  las pruebas de Vitest cubren ambos modos (con SSE conectado no hay `refetchInterval`; caído, 3 s).

### ADR-06 JWT de acceso sin refresh, rol leído de la BD
- **Contexto**: login simple por rol; desactivar a un usuario debe surtir efecto inmediato.
- **Decisión**: un único token de 8 h (jornada); en cada petición se recarga el usuario.
- **Alternativas descartadas**: refresh tokens (más superficie y código); sesiones en servidor
  (estado extra).
- **Consecuencias**: una consulta extra por petición (barata por PK); al vencer, el usuario vuelve
  a iniciar sesión.

### ADR-07 Layout como JSON versionado en `modelos_3d`
- **Contexto**: la IA propone un documento completo que el admin revisa y publica.
- **Decisión**: guardar el layout como JSONB por versión con estado; índices únicos parciales para
  "una publicada / máximo un borrador".
- **Alternativas descartadas**: posiciones normalizadas en columnas de `estantes` (mezcla datos
  registrados con propuestas sin aprobar; complica borradores).
- **Consecuencias**: la validación RN-10 vive en código (`validar_layout`), no en la BD; el
  frontend consume un único documento (carga < 10 s).

### ADR-08 Ruta más corta calculada en el backend
- **Contexto**: AC-44 pide el camino más corto sobre el layout publicado.
- **Decisión**: A* en `ruta_service.py` sobre grilla de 0,5 m (transitables: pasillos del layout +
  franja libre desde la entrada; P-14); el frontend solo dibuja la polilínea. Sin camino, la API
  responde `encontrada: false` y la UI resalta el nivel sin ruta.
- **Alternativas descartadas**: cálculo en el navegador (duplica la lógica y es más difícil de
  probar con pytest).
- **Consecuencias**: prueba unitaria determinista (`test_ruta`); grilla de 40 × 25 m = 4000 celdas,
  respuesta en milisegundos.

### ADR-09 Mismo origen: nginx de wms-web hace proxy a wms-api
- **Contexto**: SSE y cookies/cabeceras son más simples sin CORS; menos superficie pública.
- **Decisión**: solo wms-web tiene dominio; `/api/` se reenvía por la red interna de Easypanel.
- **Alternativas descartadas**: dos dominios con CORS (más configuración, API expuesta).
- **Consecuencias**: la API no es accesible directamente desde internet; para depurar se usa el
  mismo dominio o la consola de Easypanel.

### ADR-10 SQLite en memoria para pruebas
- **Contexto**: CLAUDE.md lo fija; las pruebas deben ser rápidas y sin infraestructura.
- **Decisión**: tipos y restricciones portables (CHECK, índices parciales, `Computed`, JSON con
  variante JSONB); lo exclusivo de PostgreSQL se aísla en la migración.
- **Alternativas descartadas**: solo PostgreSQL con testcontainers (más lento, requiere Docker en CI).
- **Consecuencias**: brecha de cobertura documentada en la sección 6; job opcional con PostgreSQL.

### ADR-11 Códigos HTTP de negocio (aprobado por el director, P-01 y P-06, 2026-12-14)
- **Contexto**: los AC piden 400 para RN-01/RN-03; las skills decían 409 para reglas de negocio.
- **Decisión**: 400 para RN-01, RN-03 y AJUSTE inválido; 409 solo para conflictos de unicidad o
  estado (incluido P-12); 422 para validación y layout inválido; 405 para editar o borrar
  movimientos en todos los roles (FastAPI resuelve la ruta antes de las dependencias).
- **Alternativas descartadas**: 409 para toda regla de negocio (contradice AC-14/AC-17/AC-20); 403
  para consulta en movimientos (no se puede obtener sin rutas artificiales).
- **Consecuencias**: skills `crear-endpoint-fastapi` y `escribir-pruebas` corregidas
  (`test_salida_stock_insuficiente_devuelve_400`).

### ADR-13 Cantidades `NUMERIC(14,3)` desde el inicio (decisión P-09, 2026-12-14)
- **Contexto**: el alcance admite kg, litros y metros; cambiar el tipo después afectaría BD,
  schemas, cálculos y pruebas.
- **Decisión**: cantidades `NUMERIC(14,3)` / `Decimal` en inventario, movimientos, sugerencias y
  `stock_minimo`; `productos.permite_decimales` (default false) obliga a enteros con 422
  `"Este producto solo admite cantidades enteras"`.
- **Alternativas descartadas**: `INTEGER` (propuesta inicial del arquitecto; obligaría a migrar
  más adelante); `float` (errores de redondeo en RN-01/RN-03).
- **Consecuencias**: toda la aritmética de stock y capacidad usa `Decimal`; las pruebas comparan
  con `Decimal("...")`; JSON serializa números.

### ADR-14 Parámetros configurables en la tabla `configuracion` (P-10, P-15, P-16; actualizada 2026-12-15, P-20)
- **Contexto**: valores fijos no sirven igual para maquinaria pesada y retail. La versión del
  2026-12-14 los ponía en la fila `almacen` y los repartía entre `PUT /almacen` y
  `PUT /configuracion/reposicion`; el director pidió una tabla propia editable solo por el admin
  (HU-38, HU-39).
- **Decisión**: tabla `configuracion` de una sola fila (`id = 1` con CHECK): `factor_reposicion`
  (default 2, >= 1), `ancho_min_pasillo_m` (default 2,5, > 0, solo genera advertencias del layout)
  y `ventana_rotacion_dias` (default 30, 1..365, ventana ABC; antes `almacen.dias_rotacion`).
  Columnas tipadas, no clave-valor. `GET`/`PUT /configuracion` solo admin; los servicios la leen con
  `configuracion_service.obtener_configuracion(db)` (nombre corregido, C-02).
- **Alternativas descartadas**: seguir en `almacen` (mezcla medidas físicas, que entran en el
  `estructura_hash`, con parámetros de negocio); tabla clave-valor genérica (sin CHECK por tipo).
- **Consecuencias**: `almacen` queda solo con medidas y entrada; se eliminan
  `/configuracion/reposicion` y los campos de `AlmacenOut`/`AlmacenUpdate`; la migración inserta la
  fila por defecto; `wms_lectura` necesita `SELECT` sobre `configuracion`.

### ADR-15 Estados esperados del 3D como 200 con bandera, no como 4xx (P-03, P-14, 2026-12-14; ampliada 2026-12-15, P-22)
- **Contexto**: AC-42/AC-74 piden que "no hay layout publicado" se vea como aviso, no como error;
  AC-67 pide resaltar la ubicación sin ruta con el aviso "No se encontró una ruta por los pasillos".
  El diseño inicial usaba 404 (layout) y 422 (ruta).
- **Decisión**: `GET /almacen/layout` -> 200 `{publicado, layout | null, mensaje}`;
  `GET /almacen/ruta` -> 200 `{encontrada, motivo: ok | sin_camino | sin_layout, puntos, longitud_m, mensaje}`;
  `GET /almacen/layout/sincronizacion` sin publicada -> 200 `{publicado: false, ...}`; con layout
  desactualizado -> 200 `{desactualizado: true, mensaje: "Layout desactualizado: genera uno nuevo"}`
  (P-22). Los 4xx quedan para errores reales (sesión, permisos, nivel inexistente).
- **Alternativas descartadas**: mantener 404/422 y que el frontend los trate como casos especiales:
  TanStack Query los toma como error (reintentos por defecto, `isError`, ruido en consola y en el
  monitoreo), obliga a distinguir "no hay layout" de "ruta mal escrita" por el texto del mensaje, y
  cualquier componente nuevo que olvide el caso especial mostraría una pantalla de error, que es
  justo lo que prohíbe AC-42. 204 sin cuerpo: no lleva el mensaje en español.
- **Consecuencias**: el contrato del frontend es un tipo discriminado por la bandera
  (`publicado` / `motivo`), fácil de tipar en TypeScript sin `any` y de probar en Vitest; el mensaje
  del aviso vive en un solo lugar (backend).

### ADR-12 Ocupación y color calculados solo en el backend
- **Contexto**: RN-11 debe verse igual en dashboard, 3D y reportes.
- **Decisión**: `ocupacion_service` devuelve `pct` y `color`; el frontend no recalcula umbrales.
- **Alternativas descartadas**: calcular en el cliente (dos implementaciones que pueden divergir).
- **Consecuencias**: una sola prueba de bordes (69/70/90/91 %) cubre toda la aplicación.

## 8. Cambios respecto a la arquitectura original

La arquitectura original es la del diseño del 2026-12-14 (`docs/diagrams/arquitectura-original.mmd`, que
no se borra). Lo que quedó construido al 2026-12-16, comprobado contra el código, está en
`docs/diagrams/arquitectura-final.mmd`. Los componentes del diagrama original se mantuvieron
(nginx, API con MCP en proceso, SSE, OpenRouter, PostgreSQL); la tabla recoge los cambios de diseño
y las diferencias de implementación, en orden cronológico. Las filas hasta la del layout 3D son
decisiones tomadas antes de escribir el código afectado; las siguientes corrigen esta spec para que
describa el código real.

Resumen de lo que añade el diagrama final respecto al original:

- **CI** (GitHub Actions): job `backend` (ruff y pytest en paralelo con un servicio PostgreSQL 16),
  job `frontend` (oxlint, Vitest y build) y el check `tests` que exige la regla de `main`.
- **nginx** con tres reglas: `/api/` (120 s), `/api/v1/almacen/layout/propuesta` (300 s) y
  `/api/v1/almacen/eventos` (sin búfer, 1 h); resuelve `API_UPSTREAM` cada 10 s para no dar 502
  cuando se recrea la API; `index.html` nunca se cachea.
- **Bus SSE** en `core/eventos.py` y `core/bus_sse.py` en lugar de un `eventos_service`; un
  solo worker de uvicorn, con `--timeout-graceful-shutdown 5` para cerrar los streams al apagar.
- **MCP**: SDK `mcp` 2.x (`MCPServer`), sin `lifespan`, una sesión en memoria por consulta de chat.
  Las sugerencias y la propuesta de layout reutilizan las mismas funciones de `consultas_ia.py`, pero
  sin sesión MCP. El rol `wms_lectura` es opcional: sin `MCP_DATABASE_URL` se usa `DATABASE_URL` con
  transacciones `READ ONLY`.
- **Proveedor de LLM** `ollama` además de `openrouter` y `mock`.
- **Respaldos deterministas** sin LLM: ranking de sugerencias y generador de layout en grilla.

| Fecha | Cambio | Motivo | Impacto |
|---|---|---|---|
| 2026-12-15 | Tabla `configuracion` (fila única) con `factor_reposicion`, `ancho_min_pasillo_m` y `ventana_rotacion_dias`; salen de `almacen`; `GET`/`PUT /configuracion` solo admin; se elimina `/configuracion/reposicion` (ADR-14) | Decisión del director P-20 (HU-38, HU-39) | data-model.md, api.md, RN-06/RN-10, MCP `rotacion_producto`; sin código previo |
| 2026-12-15 | SSE con polling de 3 s solo como respaldo (ADR-05) | Decisión del director P-21 (HU-30), reemplaza P-02 | api.md, sección 3.4, skill `escena-3d-almacen`; AC-48/AC-63 a cargo del analista-pm |
| 2026-12-15 | Aviso exacto `"Layout desactualizado: genera uno nuevo"`; `estructura_hash` incluye zonas | P-22 (HU-37) | `/almacen/layout/sincronizacion` con `mensaje` |
| 2026-12-15 | `GET /almacen/layout/{id}` reemplaza `/almacen/layout/versiones/{id}` | P-23 (HU-40) | api.md |
| 2026-12-15 | Sugerencia ignorable: `/ia/sugerencias/{id}/ignorar` reemplaza `/descartar`, estado `ignorada`, `ia_consultas.resultado_sugerencia` | P-25 (HU-22) | data-model.md, api.md, RN-07 |
| 2026-12-16 | Precisiones del layout 3D (PR 13, sin código previo del layout): ítem de error/advertencia `ProblemaLayout` con `pasillo_id` y `zona_id` además de `nivel_id`/`estante_id`; normalización de los campos registrados del `Layout` desde la BD al proponer, editar y publicar; el `PUT` del borrador guarda con `valido = false` en vez de 422 por RN-10; `estructura_hash` se recalcula al editar y publicar; el LLM devuelve solo posiciones y el backend ensambla el layout; generador determinista en grilla que reemplaza `seed.geometria_demo()`; el seed publica el layout inicial | Dejar `specs/almacen-3d.md` implementable sin ambigüedades (#35, #36, #38, #41, #45); los endpoints de api.md no cambian | api.md (error 422 de layout y nota de la sección Almacén 3D), data-model.md (`modelos_3d.errores`, `version`, `estructura_hash`, datos semilla), `seed.py` en el PR 13; no cambia los componentes del diagrama original |
| 2026-12-16 | Interbloqueo entre dos entradas simultáneas de productos distintos al mismo nivel: los `niveles` se bloquean con `FOR NO KEY UPDATE`; eliminar un nivel usa `FOR UPDATE` desde el principio | Lo descubrió la primera ejecución del CI en PostgreSQL (commits `4c7a4e5` y `0241691`) | Sección 2 (orden de bloqueo), `movimiento_service`, `ubicacion_service`, `tests/test_concurrencia_pg.py` |
| 2026-12-16 | SDK `mcp` 2.x: `MCPServer` en lugar de `FastMCP`, sesión en memoria por consulta y sin `lifespan` (ADR-03) | La versión instalada (2.x) cambió la API respecto a la prevista en el diseño inicial | `mcp_server/server.py`, `asistente_ia.py`; sección 1 y 2 corregidas |
| 2026-12-16 | El MCP solo lo usa el chat; las sugerencias y la propuesta de layout llaman a `consultas_ia.py` | Diferencia de implementación (PR 12 y 13): se reutilizan las mismas consultas que las herramientas, sin pasar por el protocolo | Sección 3.2 y 3.3: nota de implementación |
| 2026-12-16 | `eventos_service` se implementó como `core/eventos.py` + `core/bus_sse.py`, y `alerta_service` como funciones de `dashboard_service` | Diferencia de implementación; el bus es por proceso (un worker) | Sección 2 corregida; ADR-05 sin cambios |
| 2026-12-16 | CI en GitHub Actions con PostgreSQL 16 de servicio y check `tests` obligatorio en `main`; `ruff check` y `oxlint` en el CI | La regla de `main` exigía un check que no existía | `.github/workflows/ci.yml`; `specs/plan-pruebas.md`; sección 6 |
| 2026-12-16 | nginx: reglas de 300 s para la propuesta de layout y de SSE sin búfer, `index.html` sin caché y resolución de `API_UPSTREAM` cada 10 s | Propuesta de layout de ~60 s por intento; SSE; evitar el 502 al recrear la API | `frontend/nginx/default.conf.template` |
| 2026-12-16 | `rotacion_producto` (ABC) suma unidades salidas, no cuenta movimientos | Decisión del director (P-16) | api.md, `consultas_ia.py` |
| 2026-12-16 | Reconexión del SSE con esperas de 1, 2, 5, 10 y 30 s (la spec decía 1, 2, 5 y 30) | La implementación añadió el escalón de 10 s | Sección 3.4 corregida |

## 9. Pendiente

- Con más de un worker o réplica de wms-api el bus SSE (por proceso) deja de bastar: habría que
  pasar a `LISTEN/NOTIFY` de PostgreSQL o Redis (ADR-05).
- Sin `HEALTHCHECK` en el Dockerfile ni en `docker-compose.yml`: el sondeo de `GET /api/v1/salud` queda
  para la configuración de Easypanel.
- Duración máxima de un stream SSE (S2 de la revisión del PR #66) sin resolver.
