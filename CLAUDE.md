# WMS IA – Sistema web de gestión de almacén con IA generativa

Proyecto final de Tópicos Especiales II (UTP, 1GS-241). El humano es el director del
proyecto; los agentes proponen y ejecutan, el humano aprueba cada PR.

## Objetivo
Que el personal del almacén sepa en segundos qué hay, cuánto hay y dónde está, y reciba
sugerencias de la IA sobre dónde guardar y qué reponer. Ver specs/outcome.md.

## Stack
- Backend: Python 3.12, FastAPI, SQLAlchemy 2 (estilo 2.0, `Mapped[]`), Alembic, Pydantic v2
- BD: PostgreSQL 16 (SQLite en memoria solo para pruebas)
- Auth: JWT (pyjwt) + passlib[bcrypt]; roles: admin, supervisor, operario, consulta
- IA: servidor MCP propio en backend/mcp_server (SDK `mcp`, FastMCP); el LLM solo
  accede a datos por herramientas MCP de solo lectura. Nunca SQL generado por el LLM.
- LLM: OpenRouter con el SDK `openai` (base_url = LLM_BASE_URL, modelo = LLM_MODEL).
  Todo acceso al LLM pasa por app/services/llm/cliente.py. En pruebas y CI: LLM_PROVIDER=mock.
- Frontend: React 19 + Vite + TypeScript + Tailwind + React Router + TanStack Query + Recharts;
  lucide-react (íconos) y @fontsource-variable (fuentes locales). Componentes base en frontend/src/components/ui
  y reglas visuales en specs/ux-ui.md, "Sistema visual".
- 3D: three.js + @react-three/fiber + @react-three/drei en frontend/src/almacen3d. La escena
  se dibuja SOLO desde el layout publicado (GET /api/v1/almacen/layout); nada se inventa en el cliente.
- Reportes: CSV, Excel (openpyxl) y PDF (reportlab)
- Pruebas: pytest + httpx (backend), Vitest + Testing Library (frontend)
- Deploy: Docker; Easypanel en VPS Contabo (servicios wms-db, wms-api, wms-web)

## Estructura
- backend/app/{core,models,schemas,routers,services,deps}.py|/  lógica en services/, routers delgados
- backend/mcp_server/   herramientas MCP
- backend/tests/        pytest (un archivo por módulo: test_<modulo>.py)
- frontend/src/{pages,components,api,hooks,auth,almacen3d}; components/ui = piezas base, components/nav = menú
- specs/                fuente de verdad de requisitos: léela antes de programar

## Comandos
- Backend local: `cd backend && uvicorn app.main:app --reload`
- Pruebas backend: `cd backend && pytest -q --cov=app`
- Migración: `cd backend && alembic revision --autogenerate -m "msg" && alembic upgrade head`
- Seed: `cd backend && python -m app.seed`
- Frontend: `cd frontend && npm run dev` / `npm test` / `npm run build`
- Todo junto: `docker compose up --build`

## Reglas de negocio que NUNCA se rompen (detalle en specs/business-rules.md)
- RN-01 El stock nunca queda negativo.
- RN-02 Un traslado requiere origen ≠ destino.
- RN-03 No se supera la capacidad (kg y m³) de un nivel.
- RN-04 Los movimientos son inmutables: solo INSERT; correcciones = movimiento inverso.
- RN-05 Todo movimiento guarda usuario_id, fecha (UTC), origen y/o destino.
- RN-06 Alerta cuando el stock total de un producto < stock_minimo.
- RN-07 La IA sugiere ubicación; el movimiento solo se crea cuando el usuario confirma.
- RN-08 El rol consulta no puede escribir nada (HTTP 403).
- RN-09 El layout 3D lo propone la IA y solo un admin lo publica. Hay una versión publicada
  y como máximo un borrador.
- RN-10 Un layout es válido solo si cada nivel registrado aparece exactamente una vez, dentro
  de los límites del almacén y sin solaparse con otro estante.
- RN-11 Colores de ocupación por nivel: verde < 70 %, amarillo 70–90 %, rojo > 90 %.
- RN-12 Solo el supervisor o el admin corrigen un movimiento, con un movimiento AJUSTE que
  referencia al original y lleva un motivo.

## Convenciones de Git
- Ramas: feature/<issue>-<nombre>, fix/, docs/, test/ desde develop. Nunca commit directo a main.
- Commits: Conventional Commits + marca de autoría:
  `feat(movimientos): validar stock negativo [agent:backend-dev]`
  y trailer `Co-Authored-By: Claude <noreply@anthropic.com>`.
- Un PR por issue, con "Closes #N", usando .github/pull_request_template.md.
- Antes de abrir un PR: pytest y npm test en verde.

## Estilo de código
- Python: type hints en todo, ruff para formato, funciones < 40 líneas, errores con HTTPException
  y mensajes en español.
- Endpoints bajo /api/v1, nombres en español (productos, ubicaciones, movimientos).
- TypeScript estricto, componentes funcionales, sin `any`.

## Prohibido para los agentes
- Hacer merge a main o develop (solo el humano).
- Subir secretos (.env, API keys). Usar .env.example.
- Leer, imprimir o copiar el contenido de .env (contiene la key de OpenRouter).
- Cambiar reglas de negocio o el modelo de datos sin actualizar specs/ en el mismo PR.
- Borrar pruebas que fallan para que el CI pase.

## Registro de IA
Al terminar cada tarea, agrega una fila a specs/ai-log.md:
fecha | fase | agente | objetivo | resultado | aceptado/modificado por el humano | lección.