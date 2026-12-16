# Continuar el proyecto en otro equipo (Mac)

Pausa hecha el 2026-12-16. Este archivo dice dónde quedó el trabajo y cómo retomarlo en otra máquina.
Bórralo en el paso 12, al cerrar la documentación.

## 1. Dónde quedó

| Paso / PR | Estado |
|---|---|
| Pasos 1 a 8 (PR 1 a 10) | Fusionados en `develop` |
| 9.A specs de IA y 3D (#60) | Fusionado |
| PR 11 · MCP y chat (#61) | Fusionado · #46, #27, #28 cerrados |
| PR 12 · Sugerencia de ubicación (#62) | Fusionado · #25, #26 cerrados |
| **PR 13 · Layout 3D (#63)** | **Abierto, probado por el humano como admin, falta la revisión del code-reviewer** |
| PR 14 visor 3D, PR 15 búsqueda 3D, PR 16 resto de pantallas | Pendientes |
| Pasos 10 (CI), 11 (Easypanel) y 12 (docs y entrega) | Pendientes |

Rama de trabajo actual: `feature/layout-3d` (PR #63).

### Siguiente paso exacto
1. Que el agente `code-reviewer` revise el PR #63 y publique su revisión en GitHub.
2. Corregir lo IMPORTANTE o BLOQUEANTE que encuentre y volver a revisar.
3. El humano comenta su aprobación con `[human]` y fusiona: `gh pr merge 63 --merge --delete-branch`.
4. Cerrar a mano los issues #35, #36, #38, #41, #45, #40 y #8. `Closes` solo actúa al fusionar en `main`, y estos PRs van a `develop`.
5. Seguir con el PR 14 (9.F, visor 3D: #29, #31, #33, #34, #37).

## 2. Decisiones del director ya tomadas (no volver a preguntar)

- **Mandan las specs aprobadas sobre la guía** cuando difieren: `/ia/chat` y no `/ia/consulta`; el MCP corre dentro del proceso (ADR-03); `confirmar`/`ignorar` con `sugerencia_id`; endpoints de layout `propuesta`, `borrador/publicar` y `sincronizacion`. Cada spec tiene su sección "Ajustes respecto a la guía".
- El MCP lee en transacciones READ ONLY. El rol `wms_lectura` es opcional y se crea en el deploy (`backend/scripts/crear_rol_wms_lectura.sql`).
- La rotación ABC se calcula por **unidades** salidas (P-16).
- C-02 (layout): bloquean la publicación nivel faltante, duplicado o desconocido, nivel en otro estante, IDs desconocidos, fuera de límites, solape y esquema inválido. El resto son advertencias. El hash incluye las capacidades. Las versiones son solo para admin.
- Los merges se hacen con `--merge`, nunca con squash, para conservar la autoría humano/agente.

## 3. Pendientes del humano

- [ ] AI log (`specs/ai-log.md`): cambiar "pendiente de revisión" por aceptado o modificado en las filas de los PR 11, 12 y 13, y agregar las filas del code-reviewer.
- [ ] Commits `[human]`: hay 4 y la guía pide al menos 5. Puede ser ese commit del AI log o un ajuste de UI.
- [ ] Comentarios `[human]` de aprobación en los PRs, incluido el #63.
- [ ] Antes del deploy: nginx con `Cache-Control: no-cache` para `index.html` (si no, el navegador muestra la app vieja), crear `wms_lectura` y definir `MCP_DATABASE_URL`.

## 4. Preparar el Mac

```bash
# Herramientas
brew install git gh node@20 python@3.12
# Instalar Docker Desktop (Apple Silicon o Intel)
npm install -g @anthropic-ai/claude-code
gh auth login

# Repo
git clone https://github.com/JacquesMartinez/wms-ia.git && cd wms-ia
git checkout develop && git pull
git checkout feature/layout-3d

# Backend
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
cd ..

# Frontend
cd frontend && npm ci && cd ..
```

### `.env` (no está en git)
Copia `.env.example` a `.env` y completa `LLM_API_KEY` (tu key de desarrollo de OpenRouter, desde tu gestor de contraseñas), `LLM_MODEL` y `JWT_SECRET`.
**No pases la key por git, por chat ni por correo.**

### Levantar todo
```bash
docker compose up -d --build
docker compose exec api python -m app.seed      # en una BD nueva corre completo y publica el layout v1
```
La base del Mac empieza vacía: los datos de la PC con Windows no viajan, y no hace falta. Con el seed completo, los usuarios demo son los del README (`admin` / `Admin-demo-2026`, `operario` / `Operario-demo-2026`, etc.).

### Pruebas
```bash
cd backend && DATABASE_URL=sqlite:// JWT_SECRET=una-clave-de-prueba-de-32-bytes-minimo LLM_PROVIDER=mock .venv/bin/python -m pytest -q   # ~7 min
cd frontend && npx vitest run && npm run build
```
Pruebas de concurrencia en PostgreSQL, con un contenedor desechable:
```bash
docker run -d --rm --name wms-pg-test -e POSTGRES_USER=t -e POSTGRES_PASSWORD=t -e POSTGRES_DB=wms_test -p 55432:5432 postgres:16
cd backend && TEST_PG_URL="postgresql+psycopg://t:t@localhost:55432/wms_test" DATABASE_URL=sqlite:// JWT_SECRET=una-clave-de-prueba-de-32-bytes-minimo LLM_PROVIDER=mock .venv/bin/python -m pytest -q tests/test_concurrencia_pg.py
docker stop wms-pg-test
```

## 5. Claude Code en el Mac

- Los agentes (`.claude/agents/`) y las skills (`.claude/skills/`) vienen con el repo.
- Tus instrucciones globales (`~/.claude/CLAUDE.md` de Windows) **no viajan**: cópialas a `~/.claude/CLAUDE.md` del Mac si quieres conservarlas.
- La memoria de Claude de la PC tampoco viaja; este archivo la reemplaza.
- Prompt para retomar:
  > Lee CLAUDE.md y docs/continuar-en-otro-equipo.md. Estamos en el paso 9, PR 13 (#63) abierto. Continúa desde "Siguiente paso exacto", consúltame cuando tenga que intervenir y dame la instrucción exacta.

## 6. Avisos útiles

- Los subagentes a veces no pueden hacer `git push` (lo bloquea el control de permisos). Hazlo tú y avisa.
- Las respuestas del modelo gratuito de OpenRouter tardan entre 8 y 60 s (el layout ~60 s). Es normal.
- En Windows, Vitest fallaba si la ruta empezaba con `c:\` en minúscula; en el Mac no aplica.
