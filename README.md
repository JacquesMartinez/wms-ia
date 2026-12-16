# WMS IA

Sistema web de gestión de almacén con IA generativa: qué hay, cuánto hay y dónde está, con un almacén virtual 3D y un asistente que sugiere dónde guardar y responde preguntas sobre el inventario.

[![CI](https://github.com/JacquesMartinez/wms-ia/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/JacquesMartinez/wms-ia/actions/workflows/ci.yml)

Proyecto final de Tópicos Especiales II (UTP, 1GS-241), desarrollado por un humano que dirige el proyecto y agentes de IA que proponen y ejecutan, con un PR por issue y la aprobación del humano.

## Demo

**Demo en línea:** https://wms-wms-web.og03j0.easypanel.host

**Documentación de la API:** https://wms-wms-api.og03j0.easypanel.host/docs

Usuarios demo (contraseñas públicas de demostración que crea el seed; no son secretos reales):

| Usuario | Rol | Contraseña | Qué puede hacer |
|---|---|---|---|
| `admin` | admin | `Admin-demo-2026` | Todo: usuarios, configuración, estructura del almacén, revisión y publicación del modelo 3D |
| `supervisor` | supervisor | `Supervisor-demo-2026` | Productos, movimientos, corrección de movimientos, reportes, IA y 3D |
| `operario` | operario | `Operario-demo-2026` | Registrar movimientos, consultar stock, IA y 3D; sin reportes |
| `consulta` | consulta | `Consulta-demo-2026` | Solo lectura: dashboard, disponibilidad, historial, reportes, chat y 3D (toda escritura da 403) |

Si un usuario ya existe (por ejemplo un `admin` creado con `crear_admin`), el seed no lo toca ni cambia su clave. En un despliegue real cambia estas claves o no ejecutes el seed.

## Capturas

| | |
|---|---|
| ![Dashboard con ocupación por zona, alertas y últimos movimientos](docs/img/dashboard.png) | ![Almacén 3D con un producto resaltado y la ruta más corta desde la entrada](docs/img/almacen-3d-ruta.png) |
| Dashboard | Almacén 3D: búsqueda y ruta más corta |
| ![Asistente de IA respondiendo una pregunta sobre el inventario](docs/img/chat-ia.png) | ![Sugerencias de ubicación de la IA resaltadas en el visor 3D](docs/img/sugerencia-3d.png) |
| Asistente IA | Sugerencia de ubicación en 3D |
| ![Revisión del modelo 3D propuesto por la IA](docs/img/revision-3d.png) | ![Historial de movimientos con la corrección de un movimiento](docs/img/historial-correccion.png) |
| Revisión del modelo 3D (admin) | Historial y corrección con un movimiento AJUSTE |

## Problema y solución

Muchas empresas controlan su almacén con hojas de cálculo, papel o software que nadie actualiza. Por eso no saben dónde está cada producto, no hay trazabilidad de entradas y salidas, los quiebres de stock se detectan tarde, el espacio se usa mal y consultar el inventario exige conocimientos técnicos (detalle en [`specs/outcome.md`](specs/outcome.md)).

WMS IA responde con:

- **Catálogo y ubicaciones** en una jerarquía zona › pasillo › estante › nivel con capacidad en kg y m³.
- **Movimientos trazables** (entrada, salida, traslado) que nunca se editan: una corrección es un movimiento AJUSTE inverso con motivo.
- **Dashboard y alertas** de ocupación por colores y de productos bajo el stock mínimo.
- **Reportes** de disponibilidad y de reposición en CSV, Excel y PDF.
- **IA que sugiere y el usuario confirma:** sugerencia de ubicación y consultas en lenguaje natural. El LLM solo lee datos mediante herramientas MCP de solo lectura; nunca genera SQL ni crea movimientos.
- **Almacén virtual 3D** propuesto por la IA, revisado y publicado por el admin, con ocupación en vivo, búsqueda de productos y ruta más corta.
- **Permisos por rol** con cuatro roles y reglas de negocio RN-01 a RN-12 ([`specs/business-rules.md`](specs/business-rules.md)).

## Stack

| Capa | Tecnología |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, PyJWT, passlib y bcrypt, openpyxl y reportlab |
| Base de datos | PostgreSQL 16 (SQLite en memoria solo para pruebas) |
| IA | Servidor MCP propio (SDK `mcp` 2.x), cliente LLM con el SDK `openai` hacia OpenRouter; `mock` en pruebas y CI |
| Frontend | React 19, Vite, TypeScript, Tailwind 4, React Router, TanStack Query, Recharts |
| 3D | three.js, @react-three/fiber, @react-three/drei |
| Pruebas | pytest, httpx y pytest-xdist; Vitest y Testing Library; ruff y oxlint |
| Despliegue | Docker, nginx, GitHub Actions; Easypanel en un VPS |

## Arquitectura

```mermaid
flowchart LR
    NAV["Navegador"] -->|HTTPS| WEB["wms-web<br/>nginx + React"]
    WEB -->|"/api/ proxy"| API["wms-api<br/>FastAPI, 1 worker"]
    API -->|"SQLAlchemy, rol wms_app"| DB[("wms-db<br/>PostgreSQL 16")]
    API -->|"sesión en memoria"| MCP["mcp_server<br/>9 herramientas de lectura"]
    MCP -->|"solo SELECT, READ ONLY"| DB
    API --> LLM["services/llm/cliente.py"]
    LLM -->|"HTTPS, function calling"| OR["OpenRouter"]
    API -.->|"SSE: ocupación en vivo"| WEB
    GH["GitHub Actions<br/>ruff, pytest, Vitest, build"] -.->|"PR a develop y main"| API
```

- El navegador solo habla con `wms-web`; nginx reenvía `/api/` a `wms-api` por la red interna.
- `wms-api` aplica las reglas de negocio en `services/`, con routers delgados. Las escrituras de inventario bloquean filas en el orden producto, inventario, nivel para evitar interbloqueos.
- Todo acceso al LLM pasa por `backend/app/services/llm/cliente.py`. Sin LLM, las sugerencias y el layout usan un respaldo determinista.
- El visor 3D se dibuja solo con el layout publicado (`GET /api/v1/almacen/layout`) y se actualiza con eventos SSE; si el SSE falla, consulta cada 3 s.

Diagrama completo y verificado contra el código: [`docs/diagrams/arquitectura-final.mmd`](docs/diagrams/arquitectura-final.mmd) (el original sigue en [`docs/diagrams/arquitectura-original.mmd`](docs/diagrams/arquitectura-original.mmd)). Decisiones y cambios: [`specs/architecture.md`](specs/architecture.md), sección 8.

## Cómo correrlo en local

### Con Docker (db, api y web)

```bash
cp .env.example .env
```

Edita `.env` antes de arrancar:

- `LLM_PROVIDER=mock` para probar sin clave (respuestas simuladas). Para usar un LLM real: `LLM_PROVIDER=openrouter`, `LLM_MODEL` con el identificador de [openrouter.ai/models](https://openrouter.ai/models) y `LLM_API_KEY`. Sin clave, el chat responde 503 y las sugerencias usan el respaldo determinista.

```bash
docker compose up --build
docker compose exec api python -m app.seed   # datos demo, idempotente
```

Abre **http://127.0.0.1:5173**. Si `http://localhost:5173` te muestra otra aplicación (otro servidor local ocupando el puerto o resolviendo `localhost` distinto), usa siempre `127.0.0.1`. La API queda en `http://127.0.0.1:8000` (documentación interactiva en `/docs`) y PostgreSQL en el puerto 5432 del equipo; si ya tienes otro PostgreSQL ahí, detenlo o cambia el puerto publicado en `docker-compose.yml`.

### Sin Docker para la API y el frontend

Necesitas PostgreSQL 16 en `localhost:5432` con usuario, clave y base `wms` (por ejemplo `docker compose up -d db`), Python 3.12 y Node 22.

```bash
cp .env.example .env            # y ajusta LLM_PROVIDER como arriba

cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head            # crea las tablas (9 migraciones)
python -m app.seed              # datos demo; --volumen añade datos de rendimiento
uvicorn app.main:app --reload   # API en :8000

# en otra terminal
cd frontend
npm ci
npm run dev -- --host 127.0.0.1   # http://127.0.0.1:5173, /api se reenvía a :8000
```

Para crear solo un administrador, sin datos demo: `python -m app.crear_admin <usuario> "<nombre>"`.

### Variables de entorno

Documentadas en [`.env.example`](.env.example); nunca subas `.env`.

| Variable | Para qué sirve |
|---|---|
| `DATABASE_URL` | Base de la API; debe empezar con `postgresql+psycopg://` |
| `MCP_DATABASE_URL` | Base del servidor MCP con el rol de solo lectura `wms_lectura`; vacía = usa `DATABASE_URL` |
| `ENTORNO` | `desarrollo`, `pruebas` o `produccion`; en producción la API no arranca con un `JWT_SECRET` débil |
| `JWT_SECRET`, `JWT_EXPIRA_MIN` | Secreto aleatorio de al menos 32 bytes y vigencia del token en minutos (480) |
| `CORS_ORIGINS` | Orígenes permitidos separados por coma, sin `*` |
| `ZONA_HORARIA` | Zona IANA del almacén; define cuándo empieza el día de "movimientos de hoy" |
| `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_TIMEOUT_S` | Proveedor (`openrouter`, `ollama` o `mock`), URL, modelo, clave y tiempo máximo |
| `APP_URL` | URL pública de la app; viaja a OpenRouter en la cabecera `HTTP-Referer` |
| `OLLAMA_BASE_URL` | Solo con `LLM_PROVIDER=ollama` |
| `CHAT_LIMITE_POR_MINUTO`, `LOG_LEVEL` | Límite del chat por usuario y nivel de logs |

## Cómo desplegar en Easypanel

Un proyecto con tres servicios. La app se usa desde el dominio de `wms-web`; `wms-api` puede llevar otro si quieres publicar su documentación interactiva (`/docs`).

1. **`wms-db`**: servicio PostgreSQL 16 de Easypanel con volumen persistente y sin dominio. Anota usuario, clave, base y el nombre del host interno.
2. **`wms-api`**: aplicación desde este repositorio con el Dockerfile de `backend/`. Puerto **8000**. Al arrancar ejecuta `alembic upgrade head` y luego uvicorn con un worker. Variables (valores propios, nunca los del repositorio):
   - `DATABASE_URL=postgresql+psycopg://<usuario>:<clave>@<host interno de wms-db>:5432/<base>`: el prefijo `postgresql+psycopg://` es obligatorio.
   - `ENTORNO=produccion` y `JWT_SECRET` aleatorio de al menos 32 bytes.
   - `CORS_ORIGINS` y `APP_URL` con el dominio público de `wms-web`.
   - `ZONA_HORARIA`, `LLM_PROVIDER=openrouter`, `LLM_BASE_URL`, `LLM_MODEL` y `LLM_API_KEY`.
   - Opcional: `MCP_DATABASE_URL` con el rol `wms_lectura`. Se crea una vez con `backend/scripts/crear_rol_wms_lectura.sql` (la clave se pasa por parámetro; ver [`specs/architecture.md`](specs/architecture.md), sección 5). Sin él, el MCP usa `DATABASE_URL`.
   - Escribe los comentarios del `.env.example` en su propia línea: Easypanel no los quita al final de un valor.
3. **`wms-web`**: aplicación desde este repositorio con el Dockerfile de `frontend/` (compila con Vite y sirve con nginx). Puerto **80** y el dominio público. Variable `API_UPSTREAM=wms_wms-api:8000` (proyecto `wms`, servicio `wms-api`, puerto 8000). Sin `VITE_API_URL`: el frontend usa rutas relativas y nginx reenvía `/api/`.
4. **Datos iniciales**: en la consola de `wms-api` ejecuta `python -m app.seed` (usuarios y datos demo) o `python -m app.crear_admin <usuario> "<nombre>"` si solo quieres un administrador.
5. **Comprobación**: `https://<dominio>/api/v1/salud` responde `{"estado": "ok", "bd": "ok", ...}`. Inicia sesión con un usuario demo y abre "Almacén 3D".

Un redespliegue de `wms-api` no deja caída la web: nginx vuelve a resolver la dirección de la API cada 10 s.

## Pruebas y CI

| Suite | Resultado el 2026-12-16 |
|---|---|
| Backend (pytest) | 980 pruebas en verde y 98 % de cobertura, con PostgreSQL 16 |
| Frontend (Vitest) | 242 pruebas en verde; `npm run lint` sin avisos |

```bash
cd backend && pytest -q --cov=app          # sin PostgreSQL se omiten 16 pruebas de concurrencia
cd frontend && npm test && npm run lint && npm run build
```

El CI (`.github/workflows/ci.yml`) corre en cada pull request y push a `develop` y `main`: `ruff` y `pytest` en paralelo con un servicio PostgreSQL 16 y `LLM_PROVIDER=mock`, más `oxlint`, Vitest y el build del frontend. El check `tests` solo pasa si ambos jobs pasan y es el que exige la regla de `main`. Cómo se ejecuta cada nivel, qué archivo cubre cada criterio, las pruebas de concurrencia y lo que quedó manual o sin cubrir: [`specs/plan-pruebas.md`](specs/plan-pruebas.md).

## Agentes y skills

El desarrollo lo hicieron agentes de Claude Code definidos en [`.claude/agents/`](.claude/agents) bajo la dirección de un humano. Cada commit lleva la marca del agente (`[agent:backend-dev]`) o `[human]`, y el trailer `Co-Authored-By`. Cada issue tuvo su rama y su PR; el code-reviewer revisó los PR y solo el humano fusiona.

| Agente | Función | Modelo |
|---|---|---|
| `analista-pm` | Requisitos, criterios de aceptación, backlog e issues | sonnet |
| `arquitecto` | Arquitectura, modelo de datos, API y diagramas | opus |
| `backend-dev` | Modelos, migraciones, servicios, endpoints y servidor MCP | sonnet |
| `ux-frontend` | Pantallas, flujos y frontend React | sonnet |
| `qa-tester` | Pruebas a partir de los criterios de aceptación | sonnet |
| `code-reviewer` | Revisión de PR en GitHub, sin modificar código | opus |
| `devops-docs` | Docker, CI, README, CHANGELOG y registro de IA | sonnet |

Skills reutilizables en [`.claude/skills/`](.claude/skills): `crear-endpoint-fastapi`, `escribir-pruebas`, `escena-3d-almacen` y `flujo-git-pr`. Las reglas del proyecto para los agentes están en [`CLAUDE.md`](CLAUDE.md). El registro de cada tarea, los errores de la IA y las métricas de commits y PR están en [`specs/ai-log.md`](specs/ai-log.md).

## Indicadores

Los indicadores de éxito definidos en [`specs/outcome.md`](specs/outcome.md) y su medición están en [`docs/indicadores.md`](docs/indicadores.md).

## Especificaciones

Las specs son la fuente de verdad de los requisitos.

| Documento | Contenido |
|---|---|
| [`specs/outcome.md`](specs/outcome.md) | Problema, resultado esperado, roles, indicadores y alcance |
| [`specs/acceptance-criteria.md`](specs/acceptance-criteria.md) | 81 criterios de aceptación (AC-01 a AC-81) |
| [`specs/backlog.md`](specs/backlog.md) | Historias de usuario, prioridades e issues |
| [`specs/business-rules.md`](specs/business-rules.md) | Reglas RN-01 a RN-12 y decisiones del director |
| [`specs/data-model.md`](specs/data-model.md) | Tablas, relaciones y datos semilla |
| [`specs/api.md`](specs/api.md) | Endpoints, roles y herramientas MCP |
| [`specs/architecture.md`](specs/architecture.md) | Componentes, flujos, decisiones (ADR) y cambios respecto a la arquitectura original |
| [`specs/ia-mcp.md`](specs/ia-mcp.md) | Servidor MCP, chat y sugerencias |
| [`specs/almacen-3d.md`](specs/almacen-3d.md) | Layout 3D, validación, ruta más corta y visor |
| [`specs/ux-ui.md`](specs/ux-ui.md) | Pantallas y flujos |
| [`specs/plan-pruebas.md`](specs/plan-pruebas.md) | Niveles de prueba, cobertura de criterios y CI |
| [`specs/ai-log.md`](specs/ai-log.md) | Uso de IA: herramientas, tareas, errores y métricas |
| [`CHANGELOG.md`](CHANGELOG.md) | Historial de cambios por versión |

## Autor y licencia

Autor: [JacquesMartinez](https://github.com/JacquesMartinez). Licencia [MIT](LICENSE).
