# Plan de pruebas

Fecha de los datos: 2026-12-16, sobre la rama `docs/49-entrega-final` (incluye los PR #66, #67 y #68).
Los números de este documento son los de esa ejecución y se pueden recalcular con los comandos de la
sección 6. Criterios de aceptación: `specs/acceptance-criteria.md` (AC-01 a AC-81). Reglas de
negocio: `specs/business-rules.md` (RN-01 a RN-12).

## 1. Resultado de la última ejecución

| Suite | Resultado | Detalle |
|---|---|---|
| Backend (pytest) | **977 pruebas, todas en verde, 0 omitidas** | 98 % de cobertura de `app/` (4649 líneas, 93 sin cubrir); 2 min 13 s con `-n auto` y PostgreSQL 16 disponible |
| Frontend (Vitest) | **181 pruebas en 16 archivos, todas en verde** | `npm run lint` (oxlint): 0 avisos y 0 errores |

Sin `TEST_PG_URL` se omiten las 16 pruebas de `tests/test_concurrencia_pg.py` (961 ejecutadas y 16
omitidas). El CI siempre define `TEST_PG_URL`, así que allí no se omite ninguna.

## 2. Niveles de prueba

| Nivel | Qué comprueba | Herramienta | Dónde |
|---|---|---|---|
| Unidad de servicio y funciones puras | Reglas RN-01 a RN-12 directamente en `services/`; `validar_layout`, `estructura_hash`, generador de layout, A*, colores RN-11, ranking de sugerencias | pytest con SQLite en memoria | `backend/tests/test_layout_*.py`, `test_ruta.py`, `test_movimientos.py`, `test_ubicaciones.py` |
| Integración de API | Cada endpoint: caso feliz, 422, regla de negocio (400/409) y 403 por rol, con `TestClient` y un token por rol | pytest + httpx | un archivo `test_<módulo>.py` por módulo |
| Permisos | Recorrido de la matriz rol por endpoint, generado desde `app.routes` (AC-05) y guardia del rol consulta (RN-08) | pytest parametrizado (163 casos) | `backend/tests/test_permisos.py` |
| MCP | Las 9 herramientas, su lista exacta, sin parámetros SQL y sesión de solo lectura | pytest, transporte en memoria | `backend/tests/test_mcp_server.py` |
| IA con LLM simulado | Chat, sugerencias y propuesta de layout con `LLM_PROVIDER=mock`: herramienta correcta, sin datos inventados, 503 si falla, respaldo determinista | pytest | `test_asistente_ia.py`, `test_sugerencia.py`, `test_layout_service.py` |
| Concurrencia en PostgreSQL | Bloqueos, interbloqueos y trigger de inmutabilidad sobre el esquema de `alembic upgrade head` | pytest contra PostgreSQL 16 real | `backend/tests/test_concurrencia_pg.py` |
| Eventos en vivo | SSE y estado del almacén: se conduce el ASGI directamente porque `TestClient` se cuelga con streams infinitos | pytest | `test_almacen_eventos.py`, `test_almacen_estado.py`, `sse_helpers.py` |
| Frontend | Páginas por rol, estados de carga, vacío y error, hook SSE con reconexión y polling de respaldo, geometría del visor 3D | Vitest + Testing Library (jsdom) | `frontend/src/**/*.test.ts(x)` |
| Rendimiento | AC-29, AC-33, AC-48 y AC-49 con datos de volumen | pruebas con tiempo límite y mediciones manuales (sección 7) | `test_busqueda.py`, `test_reportes.py`, `seed --volumen` |
| Estático | `ruff check` (Python) y `oxlint` (TypeScript), `tsc -b` dentro de `npm run build` | CI | `.github/workflows/ci.yml` |

Las pruebas de PostgreSQL existen porque SQLite no ejecuta `SELECT ... FOR UPDATE`, ni el trigger de
inmutabilidad, ni el índice trigram, ni el rol de solo lectura. Las pruebas de movimientos, productos y
ubicaciones usan SQLite por velocidad; lo que depende de PostgreSQL se verifica solo en el nivel de
concurrencia.

## 3. Qué archivo cubre cada criterio

El nombre de las pruebas lleva el número del criterio (`test_ac_14_...`) y la prueba de una regla suele
citar su `RN-xx`. Esta tabla se generó buscando `AC-NN` y `AC_NN` en los archivos de prueba.

### Backend (`backend/tests/`)

| Criterios | Tema | Archivos |
|---|---|---|
| AC-01, AC-02 | Inicio de sesión | `test_auth.py` |
| AC-03, AC-04, AC-05, AC-52, AC-64, AC-65, AC-73 | Sin token, rol consulta solo lectura (RN-08), matriz de permisos | `test_permisos.py` (más `test_usuarios.py`, `test_productos.py`, `test_ubicaciones.py`) |
| AC-06 | Administración de usuarios, último admin | `test_usuarios.py` |
| AC-07, AC-08, AC-11, AC-57, AC-58, AC-60 | Productos, SKU, cantidades enteras y decimales, cambio de peso con stock | `test_productos.py` |
| AC-09, AC-10, AC-59, AC-24 (colores) | Jerarquía y capacidad de ubicaciones, RN-11 | `test_ubicaciones.py` |
| AC-77, AC-56, AC-69, AC-70 | Tabla `configuracion` y sus efectos | `test_configuracion.py` |
| AC-12 a AC-22, AC-47, AC-61, AC-62 | Entrada, salida, traslado, stock negativo, capacidad, inmutabilidad, ajuste, historial | `test_movimientos.py` |
| AC-23, AC-29, AC-79 | Stock por producto y ubicación, búsqueda en menos de 2 s con 1000 productos | `test_busqueda.py` |
| AC-24 a AC-28 | Dashboard y alertas de stock mínimo | `test_dashboard.py` |
| AC-30 a AC-33, AC-56 | Reportes de disponibilidad y reposición en JSON, CSV, Excel y PDF; protección contra inyección de fórmulas; 5000 productos y 50 000 movimientos | `test_reportes.py` |
| AC-34 a AC-37, AC-70, AC-80 | Sugerencia de ubicación, confirmar e ignorar (RN-07), clasificación ABC | `test_sugerencia.py` |
| AC-38 a AC-41, AC-72 | Chat en lenguaje natural, auditoría, solo herramientas de lectura | `test_asistente_ia.py`, `test_mcp_server.py` |
| AC-42, AC-43, AC-51, AC-53, AC-54, AC-65 | Layout publicado, validación RN-10, borrador, propuesta de la IA | `test_layout_service.py`, `test_layout_validacion.py`, `test_layout_generador.py`, `test_seed.py` |
| AC-55, AC-71, AC-78 | Layout desactualizado y `estructura_hash` | `test_layout_estado.py`, `test_layout_hash.py` |
| AC-44, AC-67, AC-74 | Búsqueda en el almacén y ruta más corta | `test_almacen_buscar.py`, `test_ruta.py` |
| AC-45, AC-75 | Estado del almacén y colores | `test_almacen_estado.py` |
| AC-48, AC-76 | Eventos SSE tras un movimiento y al publicar un layout | `test_almacen_eventos.py` |
| AC-68, AC-69 | Advertencias de layout | `test_layout_validacion.py` |
| Transversal | Manejador de 422 en español, IntegrityError a 409, salud, configuración | `test_errores.py`, `test_salud.py`, `test_health.py`, `test_config.py` |
| Seed | Conteos, idempotencia, colores RN-11, productos bajo mínimo, `--volumen` | `test_seed.py` |

### Frontend (`frontend/src/`)

Las pruebas de pantalla no citan el número de AC en su nombre; los criterios de cada pantalla son los
que declara su encabezado en `specs/ux-ui.md`. Solo `geometria.test.ts`, `Almacen3DPage.test.tsx`,
`eventos.test.tsx` y `RegistrarMovimientoPage.test.tsx` citan AC directamente.

| Archivo (pruebas) | Pantalla o módulo | Criterios (según `specs/ux-ui.md`) |
|---|---|---|
| `auth/auth.test.tsx` (9), `App.test.tsx` (2) | Sesión, rutas protegidas por rol, 401 cierra sesión | AC-01 a AC-03 |
| `pages/UsuariosPage.test.tsx` (8) | Usuarios (solo admin) | AC-06 |
| `pages/DashboardPage.test.tsx` (13) | Dashboard | AC-24 a AC-28 |
| `pages/DisponibilidadPage.test.tsx` (8) | Disponibilidad | AC-23, AC-29 |
| `pages/HistorialPage.test.tsx` (13) | Historial y corrección | AC-20 a AC-22, AC-61, AC-62 |
| `pages/ReportesPage.test.tsx` (9) | Reportes | AC-30 a AC-32, AC-56 |
| `pages/RegistrarMovimientoPage.test.tsx` (16) | Registrar movimiento, sugerencias en 3D | AC-34 a AC-37, AC-46 |
| `pages/AsistentePage.test.tsx` (15) | Asistente IA | AC-38 a AC-41 |
| `pages/RevisionLayoutPage.test.tsx` (12) | Revisión del modelo 3D (solo admin) | AC-50 a AC-54, AC-78 |
| `pages/Almacen3DPage.test.tsx` (29), `almacen3d/Visor3D.test.tsx` (5), `almacen3d/geometria.test.ts` (19) | Visor 3D, búsqueda, ruta, geometría | AC-42 a AC-47, AC-50, AC-67, AC-74 |
| `api/eventos.test.tsx` (17), `api/sse.test.ts` (5), `hooks/useRetraso.test.ts` (1) | SSE con reconexión y polling de respaldo | AC-48, AC-63, AC-75, AC-81 |

## 4. Concurrencia con PostgreSQL

`backend/tests/test_concurrencia_pg.py` (16 pruebas). Cada petición usa su propia sesión y su propio
`TestClient` en un hilo, y una barrera las lanza a la vez. El esquema sale de `alembic upgrade head`
(no de `create_all`), así que incluye el trigger de inmutabilidad y los índices parciales.

| Qué se prueba | Regla |
|---|---|
| Dos salidas simultáneas del mismo stock: solo una pasa; seis salidas nunca dejan stock negativo | RN-01 |
| Dos entradas de productos distintos al mismo nivel no superan juntas la capacidad | RN-03 |
| Entradas de productos distintos al mismo nivel no se interbloquean (prueba determinista con barrera) | RN-03 |
| Eliminar un nivel durante una entrada no se interbloquea | RN-03 |
| Dos primeras entradas al mismo producto y nivel se suman | RN-01 |
| Traslados cruzados simultáneos no se interbloquean | RN-02 |
| Dos ajustes simultáneos del mismo original: solo uno pasa; una salida y un ajuste respetan RN-01 | RN-12, RN-01 |
| El trigger impide `UPDATE` y `DELETE` directos sobre `movimientos` | RN-04 |
| Dos salidas que cruzan el mínimo publican un solo evento `alerta_stock` | RN-06 |
| Dos confirmaciones de la misma sugerencia crean un solo movimiento; confirmar e ignorar a la vez dejan un estado coherente | RN-07 |
| Dos propuestas de layout simultáneas dejan un borrador y un 409; dos publicaciones, una publica y la otra da 404 | RN-09 |

La prueba de entradas al mismo nivel falla con el código anterior a la corrección `4c7a4e5`, y la de
eliminar un nivel falla con el código anterior a `0241691`.

**Aviso:** el fixture ejecuta `DROP SCHEMA public CASCADE` sobre la base de `TEST_PG_URL`. Usa una base
desechable (la del CI y la de los comandos de abajo lo son); nunca la de desarrollo ni la de producción.

## 5. Integración continua

`.github/workflows/ci.yml`, en cada pull request a `develop` o `main` y en cada push a esas ramas:

| Job | Pasos |
|---|---|
| `backend` | PostgreSQL 16 como servicio; Python 3.12; `pip install -r requirements-dev.txt`; `ruff check .`; `pytest -q -n auto --dist loadfile --cov=app` con `DATABASE_URL=sqlite://`, `TEST_PG_URL`, `LLM_PROVIDER=mock` y un `JWT_SECRET` solo del CI |
| `frontend` | Node 22; `npm ci`; `npm run lint`; `npm test`; `npm run build` |
| `tests` | En verde solo si `backend` y `frontend` pasaron; es el check que exige la regla de la rama `main` |

`--dist loadfile` mantiene cada archivo en un mismo proceso, necesario porque las pruebas de PostgreSQL
comparten una base. El CI no usa secretos ni llama a un LLM real. Antes del CI, la suite en serie tardaba
unos 11 minutos (registro de IA, fila del 2026-12-16).

## 6. Cómo ejecutarlas

```bash
# Backend, sin PostgreSQL (se omiten las 16 pruebas de concurrencia)
cd backend
pip install -r requirements-dev.txt
DATABASE_URL=sqlite:// LLM_PROVIDER=mock pytest -q --cov=app

# Backend completo, con una base PostgreSQL desechable
docker run -d --rm --name pg-pruebas -e POSTGRES_USER=t -e POSTGRES_PASSWORD=t \
  -e POSTGRES_DB=wms_test -p 55432:5432 postgres:16
DATABASE_URL=sqlite:// LLM_PROVIDER=mock \
TEST_PG_URL=postgresql+psycopg://t:t@localhost:55432/wms_test \
JWT_SECRET=clave-solo-para-pruebas-de-32-bytes-o-mas \
pytest -q -n auto --dist loadfile --cov=app
docker stop pg-pruebas

# Frontend
cd frontend
npm ci && npm run lint && npm test && npm run build
```

Una sola prueba: `pytest -q tests/test_movimientos.py -k ac_14`. Para contar sin ejecutar:
`pytest --collect-only -q | tail -1` (977 pruebas recogidas el 2026-12-16).

## 7. Qué quedó manual o sin cubrir

| Criterio o tema | Estado |
|---|---|
| AC-49 (carga del visor 3D en menos de 10 s con unas 2000 ubicaciones) | **Manual**. Medido el 2026-12-16 en Docker local con una base de 2034 niveles y 50 520 movimientos: 0,5 s de carga del visor. No hay prueba automática; el equipo y el método de medición están en `docs/indicadores.md` |
| AC-48 (escena al día en menos de 5 s) | Eventos y reconexión cubiertos por pytest y Vitest; el tiempo extremo a extremo se midió a mano (96 a 156 ms tras el movimiento, misma base de 2034 niveles; ver `docs/indicadores.md`) |
| AC-66 (el admin edita las posiciones del borrador **en pantalla**) | La API `PUT /almacen/layout/borrador` está probada (`origen = manual`, revalidación RN-10), pero la pantalla no ofrece edición de posiciones: solo hay vista del borrador, publicar y descartar |
| AC-43 y AC-50 (fidelidad del modelo y navegación con cámara) | La geometría se prueba como función pura (`geometria.test.ts`); jsdom no dibuja WebGL, así que el render real se comprobó a mano en Chrome (registro de IA); las capturas están en `docs/img/` |
| AC-33 (reportes en menos de 1 minuto) | La prueba automática fija un límite de 60 s con 5000 productos y 50 000 movimientos (registro de IA: unos 8 s) |
| Consistencia `inventario` = suma de movimientos tras secuencias aleatorias (prevista en `specs/architecture.md` en su primera versión) | **No existe** una prueba de propiedades. Solo `test_seed.py` verifica el invariante después de la carga demo, y las pruebas de concurrencia lo comprueban en sus escenarios |
| Rol `wms_lectura` y `default_transaction_read_only` en PostgreSQL | `mcp_server/db.py` ejecuta `SET TRANSACTION READ ONLY` solo en PostgreSQL y ninguna prueba recorre esa rama; tampoco hay prueba del script `backend/scripts/crear_rol_wms_lectura.sql`. Las pruebas del MCP usan la base de SQLite en memoria (incluida una que vigila que `productos_bajo_minimo` no ejecute escrituras) |
| LLM real (OpenRouter) | Ninguna prueba automática lo llama (siempre `mock`). Se verificó a mano el 2026-12-16 la propuesta de layout (válida al primer intento) y el chat; los modelos gratuitos pueden retirarse sin aviso |
| Varios workers o réplicas de la API | No se prueba: el bus SSE es por proceso y el despliegue usa un solo worker |
| Accesibilidad, tablets reales y navegadores distintos de Chrome | Sin pruebas automáticas ni manuales registradas |
| Despliegue en Easypanel | Sin prueba automática; el CI no construye las imágenes Docker. `docker compose up --build` se probó a mano en cada PR de infraestructura |
