# Contrato de la API REST (`/api/v1`)

Fuente: `specs/acceptance-criteria.md`, `specs/business-rules.md`, `specs/data-model.md`.
Implementación: un router por recurso en `backend/app/routers/`, lógica en `app/services/`
(skill `crear-endpoint-fastapi`). Si un endpoint no está aquí, no se implementa: se pide al
arquitecto que lo agregue.

## Convenciones generales

- Base: `/api/v1`. JSON UTF-8. Nombres de recursos y campos en español.
- **Auth**: cabecera `Authorization: Bearer <jwt>` en todo salvo `POST /auth/login` y
  `GET /api/v1/salud`. Sin token, token inválido o vencido -> `401` (AC-03).
- **Roles**: `A` admin, `S` supervisor, `O` operario, `C` consulta. Un rol fuera de la columna
  "Roles" recibe `403` (RN-08, AC-04, AC-05). Además, una guardia global rechaza con `403` todo
  POST/PUT/PATCH/DELETE de `consulta` excepto `POST /auth/login` y `POST /ia/chat`.
- **Paginación**: `?pagina=1&tamano=50` (`tamano` máx. 200). Respuesta
  `Pagina[T] = {items: T[], total: int, pagina: int, tamano: int}`.
- **Fechas**: ISO 8601 en UTC (`2026-12-14T15:04:05Z`).
- **Decimales** (medidas, pesos, capacidades y **cantidades**): números JSON; el backend usa
  `Decimal`. Las cantidades admiten hasta 3 decimales (`NUMERIC(14,3)`); si el producto tiene
  `permite_decimales = false`, una cantidad con decimales da 422
  `"Este producto solo admite cantidades enteras"` (decisión P-09).
- Las referencias `P-xx` remiten a "Decisiones tomadas" de `specs/business-rules.md`.
- **Schemas Pydantic**: `<Entidad>Create`, `<Entidad>Update` (todos opcionales, PATCH),
  `<Entidad>Out` (`from_attributes=True`) en `app/schemas/<entidad>.py`.

### Errores

| Código | Cuándo | Cuerpo |
|---|---|---|
| 400 | Regla de negocio de inventario (RN-01, RN-03, AJUSTE inválido) | `{"detail": "Stock insuficiente en la ubicación de origen: disponible 5, solicitado 6"}` |
| 401 | Sin token, token inválido/vencido, credenciales malas | `{"detail": "No autenticado"}` / `{"detail": "Usuario o contraseña incorrectos"}` |
| 403 | Rol sin permiso | `{"detail": "No tiene permisos para realizar esta acción"}` |
| 404 | Recurso inexistente | `{"detail": "Producto 12 no encontrado"}` |
| 405 | PUT/PATCH/DELETE sobre movimientos, para **todos** los roles incluido consulta (FastAPI resuelve la ruta antes de las dependencias, P-06) | `{"detail": "Los movimientos no se pueden modificar ni eliminar; registre un AJUSTE"}` |
| 409 | **Solo** conflictos de unicidad o de estado (P-01) | `{"detail": "Ya existe un producto con el SKU FIL-001"}` |
| 409 | Cambio de capacidad, peso o medidas que excedería un nivel (P-12) | `{"detail": "El cambio dejaría el nivel Zona A › Pasillo 1 › Estante E3 › Nivel 2 por encima de su capacidad: 520 kg de 500 kg", "niveles_excedidos": [7]}` |
| 422 | Datos inválidos (Pydantic) | `{"detail": "Datos inválidos", "errores": [{"campo": "peso_kg", "mensaje": "Debe ser mayor que cero"}]}` |
| 422 | Layout inválido (RN-10) | `{"detail": {"mensaje": "El layout no es válido", "errores": [{"codigo", "mensaje", "nivel_id?", "estante_id?", "pasillo_id?", "zona_id?"}]}}` (`ProblemaLayout`: las claves que no aplican van en `null`; códigos en specs/almacen-3d.md, sección 4) |
| 503 | Proveedor LLM no disponible (AC-39) | `{"detail": "El asistente de IA no está disponible en este momento. Intente de nuevo más tarde."}` |

Manejadores globales en `app/main.py`: `RequestValidationError` -> 422 en español; 405 -> mensaje
en español; `IntegrityError` no previsto -> 409 genérico `"Conflicto con datos existentes"` + log.
Los mensajes exactos por regla están en `specs/business-rules.md`. Regla de códigos (P-01): 400 =
regla de inventario (RN-01, RN-03, AJUSTE inválido); 409 = conflicto de estado o unicidad;
422 = validación; 405 = editar/borrar movimientos.

---

## Matriz de permisos (fuente para `tests/test_permisos.py`, AC-05)

| Recurso / acción | A | S | O | C |
|---|---|---|---|---|
| Login, `/auth/me` | sí | sí | sí | sí |
| Usuarios (todo) | sí | no | no | no |
| Productos: leer / buscar | sí | sí | sí | sí |
| Productos: crear / editar (incl. stock mínimo) / desactivar | sí | sí | no | no |
| Almacén y ubicaciones: leer | sí | sí | sí | sí |
| Almacén y ubicaciones: crear / editar / borrar | sí | no | no | no |
| Stock y búsqueda de ubicación | sí | sí | sí | sí |
| Movimientos: registrar ENTRADA / SALIDA / TRASLADO | sí | sí | sí | no |
| Movimientos: AJUSTE | sí | sí | no | no |
| Movimientos: historial y detalle, solo lectura (P-07 b) | sí | sí | sí | sí |
| Movimientos: editar / borrar | 405 | 405 | 405 | 405 |
| Alertas de stock mínimo, dashboard | sí | sí | sí | sí |
| Reportes (P-07 a: operario 403) | sí | sí | no | sí |
| Configuración (`GET` y `PUT /configuracion`, P-20) | sí | no | no | no |
| IA: pedir / confirmar / ignorar sugerencia (P-07 c: consulta 403; P-25) | sí | sí | sí | no |
| IA: ver una sugerencia | sí | sí | sí | sí |
| IA: chat (lista blanca de consulta, P-05) | sí | sí | sí | sí |
| 3D: layout publicado, estado, eventos, buscar, ruta | sí | sí | sí | sí |
| 3D: borrador, proponer, editar, publicar, descartar, versiones archivadas, sincronización (P-04, P-07 d) | sí | no | no | no |

En la columna, "no" significa 403, salvo la fila de editar/borrar movimientos, que es 405 para
todos (P-06). `tests/test_permisos.py` debe esperar exactamente estos códigos.

Rol consulta en el frontend (P-24, HU-08, HU-36): ve el 3D, la disponibilidad (stock, búsqueda,
reportes) y el historial **sin botones de acción** (no se renderizan registrar movimiento, pedir,
confirmar o ignorar sugerencia, ni editar). Ocultar botones es solo UX: el backend responde 403 a
cualquier acción de consulta aunque se llame la API directamente (RN-08).

---

## Salud

| Método | Ruta | Roles | Respuesta |
|---|---|---|---|
| GET | `/api/v1/salud` | público | `200 {"estado": "ok", "bd": "ok", "llm_proveedor": "openrouter"\|"mock"}` (healthcheck de Easypanel; no expone secretos). Si la BD no responde: `503 {"estado": "degradado", "bd": "error", ...}` |
| GET | `/api/v1/health` | público | `200 {"status": "ok"}`: comprobación mínima de que la API está viva, sin consultar la BD (DIR-02, la usa la página de inicio) |

## Auth (`routers/auth.py`)

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| POST | `/auth/login` | público | `LoginIn {username: str, password: str}` | `200 TokenOut {access_token, token_type: "bearer", expira_en: int (s), usuario: UsuarioOut}` | 401 credenciales malas o usuario inactivo (mismo mensaje, AC-02); 422 |
| GET | `/auth/me` | A S O C | | `200 UsuarioOut` | 401 |

JWT HS256 con claims `sub` (id), `rol`, `iat`, `exp` (8 h, `JWT_EXPIRA_MIN=480`). En cada petición
se recarga el usuario de la BD: si está inactivo -> 401; el rol efectivo es el de la BD. Sin refresh
token en el MVP; el frontend redirige al login al recibir 401.

**Primer administrador.** No hay endpoint público para crearlo: se crea por consola con
`python -m app.crear_admin <username> <nombre> [--password X]` (sin `--password` la pide sin eco; 8..72 bytes; falla si el usuario ya existe). En Docker: `docker exec wms-ia-api-1 python -m app.crear_admin ...`.
Las dependencias `get_current_user`, `require_roles` y la guardia `bloquear_escritura_consulta` (RN-08)
viven en `backend/app/deps/auth.py`.

## Usuarios (`routers/usuarios.py`)

`UsuarioOut {id, username, nombre, rol, activo, creado_en}` (nunca `password_hash`).

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| GET | `/usuarios` | A | `?rol=&activo=&pagina=&tamano=` | `200 Pagina[UsuarioOut]` | 403 |
| POST | `/usuarios` | A | `UsuarioCreate {username (3-50, [a-z0-9._-]), nombre, password (8..72 bytes, límite de bcrypt), rol}` | `201 UsuarioOut` | 409 username duplicado (AC-06); 422 |
| GET | `/usuarios/{id}` | A | | `200 UsuarioOut` | 404 |
| PATCH | `/usuarios/{id}` | A | `UsuarioUpdate {nombre?, rol?, activo?, password?}` | `200 UsuarioOut` | 404; 409 `"No puede desactivar ni quitar el rol al último administrador activo"`; 422 |

No hay DELETE (los usuarios tienen historia): se desactivan con `activo=false`.

El `username` se normaliza a minúsculas y sin espacios al crear (igual que en el login), así que `Ana` y `ana` son el mismo usuario (409). Un PATCH que cambie `password` aplica la misma regla de 8..72 bytes.

## Productos (`routers/productos.py`)

`ProductoOut {id, sku, nombre, categoria, unidad_medida, largo_m, ancho_m, alto_m, volumen_m3, peso_kg, stock_minimo, permite_decimales, activo, stock_total, bajo_minimo}`.

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| GET | `/productos` | A S O C | `?q=` (SKU o parte del nombre) `&categoria=&bajo_minimo=bool&activo=true&pagina=&tamano=` | `200 Pagina[ProductoOut]` | |
| POST | `/productos` | A S | `ProductoCreate {sku, nombre, categoria, unidad_medida, largo_m>0, ancho_m>0, alto_m>0, peso_kg>0, stock_minimo>=0, permite_decimales: bool = false}` | `201 ProductoOut` | 409 SKU duplicado; 422 (AC-08; `stock_minimo` con decimales si `permite_decimales=false`) |
| GET | `/productos/categorias` | A S O C | | `200 [str]`: categorías en uso, sin repetir y en orden alfabético (incluye las de productos inactivos) | |
| GET | `/productos/{id}` | A S O C | | `200 ProductoOut` | 404 |
| GET | `/productos/sku/{sku}` | A S O C | | `200 ProductoOut` | 404 |
| PATCH | `/productos/{id}` | A S | `ProductoUpdate` (sin `sku`) | `200 ProductoOut` | 404; 409 si el cambio de peso/medidas dejaría un nivel por encima de su capacidad, informando el nivel (P-12); 409 pasar `permite_decimales` a false con stock fraccionario; 422 |
| DELETE | `/productos/{id}` | A S | | `204` (baja lógica `activo=false`) | 404; 409 `"No se puede desactivar un producto con stock"` |

Decisiones del PR de productos: el SKU se guarda en mayúsculas y sin espacios en los extremos;
`GET /productos?q=` busca por SKU o parte del nombre sin distinguir mayúsculas (no ignora acentos);
`q` se toma literal (los `%` y `_` no son comodines). `activo` sin enviar no filtra. Los `null` de un
`PATCH` se ignoran. `ProductoUpdate` admite además `activo` (reactivar con `true`; `false` equivale
al `DELETE`, con el mismo 409 si hay stock). `bajo_minimo = stock_total < stock_minimo` (un producto
nuevo con mínimo > 0 y sin stock ya está bajo mínimo). `PATCH` con peso o medidas que excedan un
nivel: 409 con `niveles_excedidos: [ids]` y el detalle de cada nivel (P-12, AC-60); pasar
`permite_decimales` a `false` con `stock_minimo` fraccionario da 422 y con stock fraccionario 409.
La validación de cantidades vive en `app/core/cantidades.py` (`validar_cantidad`), que reutilizan
movimientos y sugerencias.

## Almacén y ubicaciones (`routers/ubicaciones.py`)

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| GET | `/almacen` | A S O C | | `200 AlmacenOut {nombre, largo_m, ancho_m, alto_m, entrada: {x, z}}` | |
| PUT | `/almacen` | A | `AlmacenUpdate {nombre, largo_m>0, ancho_m>0, alto_m>0, entrada: {x, z}}` (los parámetros configurables están en `/configuracion`, P-20) | `200 AlmacenOut` | 422 (entrada fuera de límites, valores fuera de rango) |
| GET | `/ubicaciones/arbol` | A S O C | | `200 [ZonaArbol {id, codigo, nombre, descripcion, pasillos: [{id, zona_id, codigo, ancho_m, estantes: [{id, pasillo_id, codigo, largo_m, fondo_m, alto_m, niveles: [NivelArbol]}]}]}]` ordenado por código (niveles por número); `NivelArbol = NivelOut + {carga_kg, carga_m3, ocupacion_pct, color}` con `ocupacion_pct` redondeado a 1 decimal y `color` según RN-11 (sin agregados por estante/pasillo/zona: los da `/dashboard`) | |
| GET / POST | `/ubicaciones/zonas` | GET: A S O C; POST: A | `ZonaCreate {codigo, nombre, descripcion?}` | `200 [ZonaOut]` / `201 ZonaOut` | 409 código duplicado; 422 |
| PATCH / DELETE | `/ubicaciones/zonas/{id}` | A | `ZonaUpdate` | `200 ZonaOut` / `204` | 404; 409 `"La zona tiene pasillos; elimínelos primero"` |
| GET / POST | `/ubicaciones/pasillos` | GET: A S O C; POST: A | `?zona_id=` / `PasilloCreate {zona_id, codigo, ancho_m>0}` | `200 [PasilloOut]` / `201` | 404 zona inexistente (AC-09); 409; 422 |
| PATCH / DELETE | `/ubicaciones/pasillos/{id}` | A | `PasilloUpdate` | `200` / `204` | 404; 409 si tiene estantes |
| GET / POST | `/ubicaciones/estantes` | GET: A S O C; POST: A | `?pasillo_id=` / `EstanteCreate {pasillo_id, codigo, largo_m, fondo_m, alto_m}` (>0) | `200 [EstanteOut]` / `201` | 404 pasillo inexistente; 409; 422 |
| PATCH / DELETE | `/ubicaciones/estantes/{id}` | A | `EstanteUpdate` | `200` / `204` | 404; 409 si tiene niveles |
| GET / POST | `/ubicaciones/niveles` | GET: A S O C; POST: A | `?estante_id=` / `NivelCreate {estante_id, numero>=1, alto_m>0, capacidad_kg>0, capacidad_m3>0}` | `200 [NivelOut]` / `201 NivelOut` | 404 estante inexistente; 409 número repetido en el estante; 422 (AC-10) |
| GET | `/ubicaciones/niveles/{id}` | A S O C | | `200 NivelDetalle {nivel: NivelOut, contenido: [{producto: {id, sku, nombre}, cantidad}], carga_kg, carga_m3, ocupacion_pct, color, ultimos_movimientos: [MovimientoOut] (5)}` (AC-47) | 404 |
| PATCH | `/ubicaciones/niveles/{id}` | A | `NivelUpdate {alto_m?, capacidad_kg?, capacidad_m3?, activo?}` | `200 NivelOut` | 404; 409 si la nueva capacidad deja el nivel por encima de su carga actual, informando el nivel (P-12), o si se desactiva con stock; 422 |
| DELETE | `/ubicaciones/niveles/{id}` | A | | `204` | 404; 409 `"El nivel tiene movimientos; desactívelo en su lugar"` |

`NivelOut {id, estante_id, numero, alto_m, capacidad_kg, capacidad_m3, activo, ruta: "Zona A › Pasillo 1 › Estante E3 › Nivel 2"}`.
Decisiones del PR de almacén y configuración: `GET /almacen` responde `404 "El almacén aún no está
configurado"` si faltara la fila (la migración la crea); `PUT /almacen` la repone. Los códigos de
zona, pasillo y estante se guardan en mayúsculas. Cuerpos `PATCH` con `null` en un campo no anulable
se ignoran (solo `descripcion` de zona admite `null`). El 409 de capacidad (P-12) lleva
`niveles_excedidos`; un nivel con una fila de `inventario` (aunque sea con cantidad 0) no se
borra (409 `"El nivel tiene movimientos; ..."`), y la FK desde `movimientos` da el mismo 409 cuando
exista. `GET /ubicaciones/niveles/{id}` devuelve en `ultimos_movimientos` los 5 más recientes.
Todo cambio de estructura deja el layout publicado potencialmente desactualizado (AC-55, ver
`/almacen/layout/sincronizacion`).

## Stock (`routers/stock.py`)

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| GET | `/stock` | A S O C | `?producto_id=&nivel_id=&zona_id=&pagina=&tamano=` | `200 Pagina[StockOut {producto: {id, sku, nombre}, nivel: NivelOut, cantidad}]` (solo `cantidad > 0`) | |
| GET | `/stock/productos/{producto_id}` | A S O C | | `200 StockProductoOut {producto, total, sin_stock: bool, ubicaciones: [{nivel_id, zona, pasillo, estante, nivel, ruta, cantidad}]}` (AC-23, AC-29) | 404 |
| GET | `/stock/buscar` | A S O C | `?q=` (min 2 caracteres) `&limite=20` | `200 [StockProductoOut]` (AC-29, < 2 s) | 422 |

`/stock/buscar` y `GET /productos?q=` comparten el criterio de texto; `/stock/buscar` solo devuelve
productos activos, ordenados por SKU, e incluye los que no tienen stock (`sin_stock: true`,
`ubicaciones: []`, AC-29). Los tres `/stock` son solo lectura: el saldo cambia únicamente con
movimientos.

## Movimientos (`routers/movimientos.py`)

`MovimientoOut {id, tipo, producto: {id, sku, nombre}, cantidad, origen: NivelRef?, destino: NivelRef?, usuario: {id, username, nombre}, fecha, movimiento_ref_id?, motivo?, sugerencia_id?, ajustado_por_id?}`
(`NivelRef {id, ruta}`).

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| POST | `/movimientos` | A S O | `MovimientoCreate` = unión discriminada por `tipo`: `EntradaCreate {tipo: "ENTRADA", producto_id, cantidad: Decimal>0 (máx. 3 decimales), destino_nivel_id, motivo?}` / `SalidaCreate {tipo: "SALIDA", producto_id, cantidad, origen_nivel_id, motivo?}` / `TrasladoCreate {tipo: "TRASLADO", producto_id, cantidad, origen_nivel_id, destino_nivel_id, motivo?}` | `201 MovimientoOut` | 400 RN-01 / RN-03; 404 producto o nivel; 422 (RN-02, RN-05, decimales en producto entero, `tipo: "AJUSTE"` no permitido aquí) |
| POST | `/movimientos/{id}/corregir` | A S | `AjusteCreate {motivo: str (min 3)}` (el original es `{id}`; sin cantidad: el inverso siempre es total, P-08) | `201 MovimientoOut` (tipo AJUSTE, `movimiento_ref_id = {id}`, inverso total del original) | 403 O/C (AC-21); 422 sin motivo; 404 el original no existe; 400 original es AJUSTE o el inverso viola RN-01/RN-03; 409 ya ajustado (uno por original) |
| GET | `/movimientos` | A S O C | `?producto_id=&nivel_id=` (origen o destino) `&zona_id=&usuario_id=&tipo=&desde=&hasta=&pagina=&tamano=` | `200 Pagina[MovimientoOut]` orden `fecha DESC, id DESC` (AC-22) | 422 (`desde > hasta`) |
| GET | `/movimientos/{id}` | A S O C | | `200 MovimientoOut` | 404 |
| PUT / PATCH / DELETE | `/movimientos/{id}` | nadie | | | 405 para todos los roles, incluido consulta (RN-04, AC-19, P-06, P-19); prueba en `tests/test_movimientos.py` (los tres métodos y el original intacto) |

El usuario y la fecha nunca vienen en el request (RN-05): si llegan, 422 `"Campo no permitido"`.
Producto o nivel inactivo al crear: 404; un AJUSTE que devolvería stock a un nivel o producto inactivo: 400
(`"El nivel {id} está inactivo"`). `desde`/`hasta` son instantes ISO 8601 inclusivos (sin zona = UTC).
Un 405 fuera de `/movimientos` responde `{"detail": "Método no permitido"}`. Para la pantalla de corrección
(AC-62) el backend expone `ajustado_por_id` (deshabilita "Corregir") y `GET /movimientos/{id}`; el texto de
ayuda es del frontend. `ultimos_movimientos` de `GET /ubicaciones/niveles/{id}` ya devuelve `MovimientoOut`.
Tras confirmar la transacción se publica el evento `inventario` (y `alerta_stock` si cambia el estado bajo
mínimo) en el punto de extensión `app/core/eventos.py`; el SSE (`/almacen/eventos`) los consume
(`app/core/bus_sse.py`).

## Alertas y dashboard (`routers/dashboard.py`)

| Método | Ruta | Roles | Request | Respuesta |
|---|---|---|---|---|
| GET | `/alertas/stock-minimo` | A S O C | | `200 [AlertaOut {producto: {id, sku, nombre}, stock_total, stock_minimo, faltante}]` (RN-06, AC-26, AC-27) |
| GET | `/dashboard` | A S O C | | `200 DashboardOut {ocupacion_general: Ocupacion, ocupacion_por_zona: [{zona: {id, codigo, nombre}, ...Ocupacion}], bajo_minimo: [AlertaOut], movimientos_recientes: [MovimientoOut] (10), movimientos_hoy: int, generado_en}` (AC-24, AC-25, AC-28) |

`Ocupacion {carga_kg, capacidad_kg, pct_kg, carga_m3, capacidad_m3, pct_m3, pct, color}` con
`pct = max(pct_kg, pct_m3)` y `color` según RN-11.

Decisiones del PR 9: la ocupación agrega **niveles activos** (Σ carga / Σ capacidad, % a 1 decimal ROUND_HALF_UP,
color con `color_ocupacion`, P-11); una zona sin niveles activos sale con capacidad 0 y `pct` 0; las zonas van
por código. `bajo_minimo` = productos activos con Σ inventario < `stock_minimo` (RN-06), ordenado por `faltante`
desc y luego SKU, sin límite; es el mismo contenido que `GET /alertas/stock-minimo`. `movimientos_hoy` = movimientos
con `fecha` desde las 00:00 del día **en la zona horaria del almacén** (`ZONA_HORARIA`, por defecto
`America/Panama`), convertidas a UTC. Los decimales viajan como número JSON. Evento `alerta_stock`
`{producto_id, bajo_minimo: bool}` (por `core/eventos.py`, tras el commit) cuando un movimiento o ajuste cruza el
umbral en cualquier sentido.

## Reportes (`routers/reportes.py`)

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| GET | `/reportes/disponibilidad` | A S C | `?formato=json\|csv\|xlsx\|pdf` (default json) `&categoria=&zona_id=` | json: `200 {generado_en, filas: [{sku, nombre, categoria, unidad_medida, ubicaciones: [{ruta, cantidad}], total}]}`; archivos: `200` con `Content-Type` (`text/csv; charset=utf-8`, `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`, `application/pdf`) y `Content-Disposition: attachment; filename="disponibilidad_YYYYMMDD.ext"` (AC-30, AC-32) | 403 O; 422 formato no soportado |
| GET | `/reportes/reposicion` | A S C | `?formato=json\|csv\|xlsx\|pdf` | json: `200 {generado_en, factor, filas: [{sku, nombre, stock_total, stock_minimo, cantidad_sugerida}], mensaje?: "No hay productos para reponer"}` (AC-31, AC-56); `factor` = `configuracion.factor_reposicion` leído por el servicio | 403 O; 422 |

Los archivos se generan desde la **misma** función que el JSON (mismos datos que la pantalla,
AC-32). CSV con BOM UTF-8 para que Excel muestre bien los acentos.
Cantidad a reponer (RN-06, AC-56): `cantidad_sugerida = stock_minimo × factor_reposicion − stock_total`,
solo para productos bajo mínimo (`stock_total < stock_minimo`); con `factor >= 1` siempre es > 0. Redondeo (decisión de implementación): en productos que no admiten decimales la cantidad sugerida se redondea hacia arriba al entero; en los que sí, a 3 decimales hacia arriba.

Tiempo de generación (AC-33): todos los formatos devuelven la cabecera `X-Tiempo-Generacion-Ms` (expuesta por CORS) y el JSON incluye `tiempo_generacion_ms` en el cuerpo. Disponibilidad: solo productos activos; los sin stock salen con `ubicaciones: []` y `total: 0`; con `zona_id` solo aparecen (y suman) los productos con stock en esa zona. Columnas de archivo: disponibilidad `SKU, Nombre, Categoría, Unidad, Ubicaciones ("ruta: cantidad; ..."), Total`; reposición `SKU, Nombre, Stock total, Stock mínimo, Cantidad sugerida`. CSV con separador coma. PDF y Excel sin filas incluyen el mensaje "No hay productos para reponer".

## Configuración (`routers/configuracion.py`)

Fila única de la tabla `configuracion` (P-20, HU-38, HU-39). Solo el admin la ve y la cambia; los
servicios internos (reportes, layout, rotación, MCP) la leen directamente sin pasar por la API.
`ConfiguracionOut {factor_reposicion, ancho_min_pasillo_m, ventana_rotacion_dias, actualizado_en?, actualizado_por?: {id, username}}`.

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| GET | `/configuracion` | A | | `200 ConfiguracionOut` (por defecto `{factor_reposicion: 2, ancho_min_pasillo_m: 2.5, ventana_rotacion_dias: 30}`) | 403 S O C |
| PUT | `/configuracion` | A | `ConfiguracionUpdate {factor_reposicion: Decimal >= 1 (máx. 2 decimales), ancho_min_pasillo_m: Decimal > 0 (máx. 2 decimales, < 100), ventana_rotacion_dias: int 1-365}` (los tres obligatorios) | `200 ConfiguracionOut` | 403 S O C; 422 con mensajes en español: `"El factor de reposición debe ser mayor o igual a 1"`, `"El ancho mínimo de pasillo debe ser mayor que cero"`, `"La ventana de rotación debe estar entre 1 y 365 días"` |

Cambiar `ancho_min_pasillo_m` no modifica layouts guardados: las advertencias se recalculan al
proponer, editar o publicar un borrador. Cambiar `configuracion` no deja desactualizado el layout
publicado (no forma parte del `estructura_hash`, P-22).

## IA (`routers/ia.py`)

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| POST | `/ia/sugerir-ubicacion` | A S O | `SugerenciaIn {producto_id, cantidad: Decimal>0, origen_nivel_id?}` | `201 SugerenciaOut {id, producto, cantidad, estado: "pendiente", consulta_id, fuente: "llm"\|"determinista", propuestas: [{nivel_id, ruta, orden, justificacion, ocupacion_resultante_pct}], mensaje?}`; `propuestas: []` + `mensaje "No hay ubicaciones con capacidad suficiente para 20 unidad"` (cantidad + `unidad_medida` del producto) si no hay espacio (AC-34, AC-35, AC-37) | 403 C (P-07 c); 404 producto; 422 (incl. decimales en producto entero) |
| GET | `/ia/sugerencias/{id}` | A S O C | | `200 SugerenciaOut` (el 3D la usa para resaltar, AC-46) | 404 |
| POST | `/ia/sugerencias/{id}/confirmar` | A S O | `{nivel_id}` (uno de los propuestos) | `201 MovimientoOut` (ENTRADA, o TRASLADO si la sugerencia tiene origen; `usuario_id` = quien confirma, AC-36) | 403 C; 404; 409 ya confirmada/ignorada; 422 nivel no propuesto; 400 RN-01/RN-03 al confirmar |
| POST | `/ia/sugerencias/{id}/ignorar` | A S O | (sin cuerpo) | `200 SugerenciaOut (estado "ignorada")`; no crea movimientos ni toca inventario (HU-22, P-25) | 403 C; 404; 409 `"La sugerencia ya fue confirmada o ignorada"` |

Detalles de la sugerencia (PR 12): `SugerenciaOut` incluye además `origen_nivel_id?` y `nivel_confirmado_id?`. Si se
informa `origen_nivel_id`, ese nivel se excluye de los candidatos y al confirmar se crea un TRASLADO. Los candidatos y la
clase ABC salen de las mismas funciones de solo lectura que las herramientas MCP `niveles_disponibles` y
`rotacion_producto`; se toman todos los niveles donde cabe la cantidad, se rankean (RN-03) y los 5 mejores van al LLM
(`temperature = 0`, respuesta JSON), que elige 3 con una justificación de una línea. Si el LLM falla, no responde, devuelve
JSON inválido o niveles que no están entre los candidatos, `fuente = "determinista"` con los 3 primeros del ranking, justificación por plantilla y
`ia_consultas.estado = "fallback"`. Con menos de 3 candidatos se devuelven todos.

Resultado de la sugerencia (P-25): al crearla, `ia_consultas.resultado_sugerencia = "pendiente"`;
`confirmar` lo pasa a `"aceptada"` e `ignorar` a `"ignorada"`, en la misma transacción que cambia
`sugerencias_ubicacion.estado`. Una sugerencia que nadie resuelve queda `pendiente` (no hay
vencimiento en el MVP). Solo puede ignorarla un rol con escritura (A S O); en el MVP cualquiera de
ellos, no solo quien la pidió (igual que confirmar).
| POST | `/ia/chat` | A S O C | `ChatIn {pregunta: str (1-1000), historial?: [{rol: "usuario"\|"asistente", texto}] (máx. 10)}` | `200 ChatOut {respuesta, herramientas_usadas: [{nombre, argumentos}], consulta_id, nivel_ids: [int]}`; `nivel_ids` = niveles que aparecieron en los resultados de las herramientas (orden de aparición, sin repetir; `[]` si ninguno) para el botón "Ver en 3D" (AC-38, AC-41) | 422; 503 LLM no disponible (AC-39); 429 `"Demasiadas consultas; espere un momento"` (límite 20/min por usuario) |

Chat (HU-23, HU-24): el LLM recibe el prompt de sistema, el `historial` y la pregunta, con `temperature = 0`, y puede
pedir herramientas MCP hasta **5 vueltas**; si las agota responde `"No pude completar la consulta."`. El límite
de 20 por minuto se cuenta en `ia_consultas` (`tipo = 'chat'`, por usuario, último minuto); la consulta
rechazada con 429 no se audita. Si el proveedor falla, hay timeout (`LLM_TIMEOUT_S`) o devuelve un error: `503
"El asistente no está disponible en este momento. Inténtelo de nuevo más tarde."` y la fila de `ia_consultas` queda con
`estado = 'error'` y las herramientas que alcanzó a usar. Cada herramienta queda en `ia_consultas.herramientas` como
`{nombre, argumentos, ok, duracion_ms}` (`ok = false` y `error` si falló; el LLM recibe solo un mensaje genérico y puede reintentar). `texto` y `sku` de las herramientas admiten máx. 100 caracteres.

Garantías: ningún endpoint de IA escribe en `inventario` ni `movimientos` salvo `confirmar`, que es
una acción explícita del usuario (RN-07). El chat responde que no puede ejecutar acciones si se le
pide modificar datos (AC-41). Cada llamada queda en `ia_consultas`.

## Almacén 3D (`routers/almacen3d.py`)

`LayoutOut {id, version, estado, layout: Layout, valido, errores, advertencias, origen, creado_en, publicado_en?}`.
`Layout` = esquema de la skill `escena-3d-almacen` (`app/schemas/layout.py` y
`frontend/src/almacen3d/types.ts`):
`{version, almacen: {largo, ancho, alto, entrada: {x, z}}, zonas: [{id, codigo, x, z, largo, ancho}], pasillos: [{id, zona_id, x1, z1, x2, z2, ancho}], estantes: [{id, pasillo_id, x, z, largo, fondo, rotacion, niveles: [{nivel_id, numero, y, alto}]}]}`.

| Método | Ruta | Roles | Request | Respuesta | Errores |
|---|---|---|---|---|---|
| GET | `/almacen/layout` | A S O C | | Siempre `200 LayoutPublicadoOut {publicado: bool, layout: LayoutOut \| null, mensaje: str \| null}`. Con publicada: `{publicado: true, layout: {...}, mensaje: null}` (AC-42). Sin publicada (P-03): `{publicado: false, layout: null, mensaje: "Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta."}` | 401 |
| GET | `/almacen/layout/borrador` | A | | `200 LayoutOut` | 404 `"No hay un borrador de layout"` |
| POST | `/almacen/layout/propuesta` | A | `{instrucciones?: str (máx. 500)}` | `201 LayoutOut` (borrador; `origen` ia o determinista; `valido`/`errores` informados, AC-54) | 403; 409 ya hay borrador (AC-53); 422 sin almacén, sin niveles registrados o con más de 50 niveles en un estante; 503 no aplica (usa respaldo determinista) |
| PUT | `/almacen/layout/borrador` | A | `{layout: Layout}` | `200 LayoutOut` (`origen = manual`, revalidado) | 403; 404 sin borrador; 422 esquema inválido, también si una medida queda en 0 al redondear a mm (el borrador no cambia) |
| POST | `/almacen/layout/borrador/publicar` | A | | `200 LayoutOut` (publicado; la anterior pasa a archivado, AC-52) | 403 `"Solo un administrador puede publicar el layout"` (RN-09, AC-52; C-02); 404 sin borrador; 422 RN-10 con errores (AC-51; la publicada no cambia) |
| DELETE | `/almacen/layout/borrador` | A | | `204` (descartar) | 403; 404 |
| GET | `/almacen/layout/versiones` | A | `?pagina=&tamano=` | `200 Pagina[LayoutResumen {id, version, estado, origen, creado_en, publicado_en}]` orden `version DESC` (publicada, archivadas y borrador si existe; HU-40, P-23) | 403 |
| GET | `/almacen/layout/{id}` | A | `id: int` | `200 LayoutOut` de esa versión, en **solo lectura** (archivada o publicada; HU-40, P-04, P-23). Reemplaza a `/almacen/layout/versiones/{id}`. Se declara después de las rutas literales (`/borrador`, `/versiones`, `/sincronizacion`, `/propuesta`) para que no las capture | 403; 404 `"Versión de layout {id} no encontrada"` |
| GET | `/almacen/layout/sincronizacion` | A | | `200 {publicado: bool, desactualizado: bool, niveles_faltantes: [id], niveles_sobrantes: [id], estructura_cambiada: bool, mensaje: str \| null}` (AC-55, HU-37; desactualizado si cambia el conjunto de niveles activos o el `estructura_hash`, sin contar inventario, P-17, P-22). Desactualizado: `mensaje = "Layout desactualizado: genera uno nuevo"` (texto exacto, el frontend lo muestra al admin como aviso en la vista 3D). Al día: `mensaje = null`. Sin publicada: `200 {publicado: false, desactualizado: true, ..., mensaje: "Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta."}` (mismo criterio que `GET /almacen/layout`) | 403 |
| GET | `/almacen/estado` | A S O C | | `200 EstadoOut {generado_en, layout_version: int \| null, niveles: [{nivel_id, carga_kg, carga_m3, ocupacion_pct, color}]}` (RN-11, AC-45; `layout_version` = versión publicada vigente, para la resincronización de AC-75) | |
| GET | `/almacen/eventos` | A S O C | cabecera Authorization (el cliente usa `fetch` con streaming, no `EventSource`) | `200 text/event-stream`: `event: inventario` `data: {"niveles": [3, 8], "movimiento_id": 120}`; `event: alerta_stock` `data: {"producto_id": 5, "bajo_minimo": true}`; `event: layout` `data: {"version": 4}`; comentario `: ping` cada 25 s (AC-48) | 401 |
| GET | `/almacen/buscar` | A S O C | `?q=` (SKU o nombre) | `200 [{producto: {id, sku, nombre}, niveles: [{nivel_id, estante_id, ruta, cantidad, en_layout}]}]`; `[]` si no está en el almacén (AC-44). `en_layout`: `false` si el layout publicado no dibuja ese nivel (sin layout publicado, todos `false`) | 401; 422 `q` ausente o de menos de 2 caracteres (`"La búsqueda requiere al menos 2 caracteres"`) |
| GET | `/almacen/ruta` | A S O C | `?nivel_id=&desde_nivel_id=` (opcional; por defecto la entrada) | `200 RutaOut {encontrada: bool, motivo: "ok" \| "sin_camino" \| "sin_layout", puntos: [[x, z], ...], longitud_m: number \| null, mensaje: str \| null}`. Con camino: `{encontrada: true, motivo: "ok", puntos: [...], longitud_m: 42.5, mensaje: null}`. Sin camino (P-14, AC-67): `{encontrada: false, motivo: "sin_camino", puntos: [], longitud_m: null, mensaje: "No se encontró una ruta por los pasillos"}`. Sin layout publicado (P-03, AC-74): `{encontrada: false, motivo: "sin_layout", puntos: [], longitud_m: null, mensaje: "Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta."}` | 404 `"Nivel {id} no encontrado"` (o nivel no presente en el layout publicado); 422 parámetros inválidos |

Precisiones del PR 14 (backend):
- `GET /almacen/estado`: todos los niveles **activos** (también los vacíos, con carga 0 y `verde`),
  ordenados por `nivel_id`; `carga_kg`, `carga_m3` y `ocupacion_pct` son números JSON (como en
  `/ubicaciones/arbol`). Color y porcentaje salen de `ocupacion_service.calcular_ocupacion` (mismos
  valores que `GET /ubicaciones/niveles/{id}`). Un número fijo de consultas (3), válido para ~2000
  niveles. Los niveles inactivos no salen. `layout_version` es `null` mientras no haya layout publicado.
- `GET /almacen/eventos`: responde `200` enseguida con el comentario `: conectado` (para que las
  cabeceras lleguen aunque no haya eventos) y las cabeceras `Cache-Control: no-cache` y
  `X-Accel-Buffering: no`; después, un `: ping` cada 25 s. Los comentarios (líneas que empiezan por
  `:`) no son eventos: el cliente los ignora. Solo viajan `inventario`, `alerta_stock` y `layout`.
  `401 {"detail": "No autenticado"}` sin token, con token inválido o vencido (antes de abrir el stream).
- El servidor cierra el stream de un cliente que no consume (cola de 100 eventos llena); el cliente
  reconecta y se resincroniza con un `GET /almacen/estado` (AC-63). No hay `id:` ni `Last-Event-ID`:
  no se reenvían eventos perdidos.
- El bus es **por proceso** (memoria): hoy un solo proceso uvicorn. Con varios workers/réplicas
  habría que pasar a Redis o `LISTEN/NOTIFY`: el polling de respaldo no cubre ese caso, porque está
  apagado mientras el SSE siga conectado.
- El stream no retiene sesión ni conexión de BD mientras está abierto (verificado con más clientes
  SSE que el tamaño del pool).

Precisiones del PR 13 (detalle en `specs/almacen-3d.md`): `errores` y `advertencias` son listas de
`ProblemaLayout {codigo, mensaje, nivel_id, estante_id, pasillo_id, zona_id}` (ids en `null` si no
aplican). Al proponer, editar y publicar, el backend reescribe desde la BD los campos registrados
del `Layout` (medidas, `numero`, `y`, `zona_id`, `pasillo_id`, `almacen`, `version`; P-13) y
recalcula `estructura_hash` y `advertencias`. En el `PUT` los errores RN-10 no dan 422: el borrador
se guarda con `valido = false` y sus `errores` (422 solo si el JSON no pasa el esquema). Mensajes
del 422 de la propuesta: `"El almacén aún no está configurado"` y `"No hay niveles activos
registrados; registre la estructura antes de proponer un layout"`.

No existe endpoint para restaurar una versión archivada (fuera del alcance, P-04): las versiones
archivadas solo se consultan (P-23); la UI no ofrece editar ni publicar sobre ellas. Las
`advertencias` del layout (`ESTANTE_SIN_PASILLO`, `PASILLO_ANGOSTO` según
`configuracion.ancho_min_pasillo_m`) no impiden publicar (P-15).

Ruta (P-14): A* sobre grilla de 0,5 m; transitables = rectángulos de pasillo del layout + franja
libre desde la entrada; celdas bajo estantes bloqueadas.

Precisiones del PR 15 (backend; geometría detallada en `specs/almacen-3d.md`, sección 11):
- `GET /almacen/buscar`: reutiliza la búsqueda de productos (SKU o nombre, sin distinguir
  mayúsculas, comodines como texto; no ignora acentos, igual que `GET /productos`). Solo productos
  activos **con existencias** (`cantidad > 0`); máximo 20 productos (el límite se aplica después de
  descartar los que no tienen stock). Niveles ordenados por zona, pasillo, estante y número. La
  búsqueda **no depende del layout**: sin modelo 3D publicado igual dice dónde hay stock y el aviso
  de "sin modelo 3D" lo da `GET /almacen/ruta` (`sin_layout`); `en_layout` (campo añadido al
  contrato) deja al cliente resaltar solo lo que el 3D dibuja y avisar del resto (layout
  desactualizado, P-17).
- `GET /almacen/ruta`: orden de comprobaciones: 404 si `nivel_id` o `desde_nivel_id` no existen en
  la BD; `200 sin_layout` si no hay layout publicado; 404 (mismo texto `"Nivel {id} no encontrado"`)
  si existe pero el layout publicado no lo dibuja; después el cálculo. `nivel_id` es obligatorio
  (`>= 1`, 422 si falta, no es entero o es menor que 1); `desde_nivel_id` es opcional (`>= 1`).
- `puntos`: solo vértices `[x, z]` en metros, redondeados a 3 decimales. Sin `desde_nivel_id`, el
  primer punto es **exactamente** la entrada del almacén; con él, el centro de la celda frente al
  estante de `desde_nivel_id`. El último es el centro de la celda de pasillo frente al estante del
  nivel (a 0,25 m de su cara). `longitud_m` = longitud de la polilínea de `puntos`, a 2 decimales.
  Origen y destino en el mismo frente (p. ej. otro nivel del mismo estante): `puntos` con el mismo
  punto dos veces y `longitud_m = 0` (el cliente no dibuja nada visible).
- Todos los niveles de un estante comparten destino. Si la celda frente al centro del estante no es
  alcanzable pero otra de la misma fila sí, la ruta termina en esa.
- `niveles_disponibles` (MCP) y la sugerencia de ubicación: `distancia_entrada_m` son los metros por
  los pasillos desde la entrada hasta el frente del nivel (mismo valor que `longitud_m` de la ruta),
  calculados con **un solo recorrido** desde la entrada para todos los candidatos. `null` sin layout
  publicado, o con layout para un nivel que no se dibuja o al que no se llega.
- Rendimiento medido con un layout de 2000 niveles (420 x 100 m, 840 x 200 celdas): ruta de punta a
  punta < 0,1 s; peor caso (sin camino tras recorrer 90 000 celdas) ~0,4 s.

**Estados esperados del 3D: 200 con bandera, no errores (P-03, P-14).** "No hay layout publicado"
y "no hay ruta" son situaciones normales del negocio, no fallos de la petición; por eso
`GET /almacen/layout` y `GET /almacen/ruta` responden 200 con una bandera (`publicado`,
`encontrada` + `motivo`) y el `mensaje` en español listo para mostrar. Interpretación del frontend:
- `publicado: false` -> muestra el `mensaje` como **aviso** (componente informativo, no pantalla de
  error), no monta el `<Canvas>`, no llama a `/almacen/ruta` y la búsqueda 3D muestra el mismo aviso
  (AC-42, AC-74). Al llegar `event: layout` se vuelve a pedir el layout.
- `encontrada: false, motivo: "sin_camino"` -> resalta el estante y el nivel, no dibuja `<Line>` y
  muestra el `mensaje` como aviso (AC-67).
- `encontrada: false, motivo: "sin_layout"` -> mismo aviso que `publicado: false`.
- Los códigos 4xx/5xx de estos endpoints sí son errores (sesión vencida, nivel inexistente, caída
  del servidor) y se muestran como tales.

**SSE con polling de respaldo (P-02 reemplazada por P-21, HU-30).** El mecanismo principal es SSE
en `GET /almacen/eventos`. Al recibir `event: inventario`, el frontend invalida la query
`almacen-estado` de TanStack Query y la vuelve a pedir una vez (actualización disparada por evento).
Si la conexión se corta, el cliente se reconecta con espera creciente (1 s, 2 s, 5 s, máx. 30 s) y,
al reconectar, pide **una sola vez** `GET /almacen/estado` para resincronizar (AC-63). Si su
`layout_version` coincide con la versión dibujada, solo se actualizan colores y contenido sin
reconstruir la escena (AC-75); si difiere, se pide `GET /almacen/layout` y se reconstruye (equivale
a un `event: layout`, AC-76).
**Respaldo:** mientras SSE no esté disponible (el `fetch` a `/almacen/eventos` falla, responde
distinto de 200 o la conexión está caída y aún no reconecta), la query `almacen-estado` usa
`refetchInterval: 3000` (polling cada 3 s de `GET /almacen/estado`, que también trae
`layout_version`). En cuanto SSE vuelve a conectar, `refetchInterval` pasa a `false`. Con SSE
conectado no hay polling. Es la única query del 3D con `refetchInterval`, y solo condicionado al
estado de la conexión SSE.

---

## Herramientas MCP (solo lectura, `backend/mcp_server/`)

Reglas (AC-40): todas son de **solo lectura**, con parámetros tipados; **ninguna acepta SQL, nombres
de tabla ni filtros libres**. Usan una sesión de BD de solo lectura (ver architecture.md, ADR-03) y
limitan resultados (`limite` máx. 50). Devuelven JSON; listas vacías cuando no hay datos (la IA
debe decir que no hay información, AC-39).

| Herramienta | Parámetros | Retorno | Uso |
|---|---|---|---|
| `buscar_productos` | `texto: str`, `limite: int = 10` | `[{id, sku, nombre, categoria, unidad_medida, stock_total, stock_minimo}]` | chat |
| `stock_producto` | `producto_id: int \| None`, `sku: str \| None` (uno obligatorio) | `{producto, total, ubicaciones: [{nivel_id, zona, pasillo, estante, nivel, ruta, cantidad}]}` o `{encontrado: false}` | chat (AC-38) |
| `productos_bajo_minimo` | `limite: int = 50` | `{factor, productos: [{sku, nombre, stock_total, stock_minimo, cantidad_sugerida}]}` | chat ("¿qué debo reponer?") |
| `ocupacion_almacen` | ninguno | `{general: Ocupacion, zonas: [{codigo, nombre, ...Ocupacion}]}` ordenadas por `pct` desc | chat ("¿qué zona está más llena?") |
| `ocupacion_nivel` | `nivel_id: int` | `{ruta, capacidad_kg, capacidad_m3, carga_kg, carga_m3, ocupacion_pct, color, contenido: [{sku, nombre, cantidad}]}` | chat |
| `movimientos_recientes` | `producto_id: int \| None`, `nivel_id: int \| None`, `tipo: str \| None` (enum), `dias: int = 7` (máx. 90), `limite: int = 20` | `[{id, tipo, sku, cantidad, origen, destino, usuario, fecha}]` | chat |
| `rotacion_producto` | `producto_id: int` (la ventana es `configuracion.ventana_rotacion_dias`, por defecto 30) | `{producto_id, ventana_rotacion_dias, salidas_periodo, clase: "A"\|"B"\|"C"}` (ABC; sin historial = C, P-16, P-20) | sugerencias, chat |
| `niveles_disponibles` | `producto_id: int`, `cantidad: Decimal`, `limite: int = 10` | `[{nivel_id, ruta, zona, capacidad_libre_kg, capacidad_libre_m3, ocupacion_resultante_pct, distancia_entrada_m}]` (solo niveles donde cabe toda la cantidad, RN-03) | sugerencias (AC-35, AC-37) |
| `estructura_almacen` | ninguno | `{almacen: {largo, ancho, alto, entrada}, zonas: [{id, codigo, nombre, pasillos: [{id, codigo, ancho_m, estantes: [{id, codigo, largo_m, fondo_m, alto_m, niveles: [{nivel_id, numero, alto_m, capacidad_kg, capacidad_m3}]}]}]}]}` | propuesta de layout (AC-54) |

Detalles de implementación (PR 11): `ocupacion_nivel` incluye también `nivel_id`; `ocupacion_nivel`,
`rotacion_producto` y `stock_producto` devuelven `{encontrado: false}` si el id o SKU no existe; `stock_producto` sin
`producto_id` ni `sku` es un error de herramienta. `movimientos_recientes.tipo` es un enum (`ENTRADA`, `SALIDA`,
`TRASLADO`, `AJUSTE`). `rotacion_producto` suma las **unidades salidas** (`cantidad` de los movimientos SALIDA) del producto en la
ventana (decisión del director, 2026-12-15; `salidas_periodo` son unidades); la población del 20 %/30 % son los productos con al menos una salida y los empates
comparten clase. `niveles_disponibles` solo considera niveles activos, ordena por número de nivel (más bajos
primero), luego `ocupacion_resultante_pct` y `nivel_id`, y devuelve `distancia_entrada_m` en metros por los pasillos (P-14) cuando hay un
layout publicado y `null` si no lo hay (PR 15); lanza error de herramienta si `cantidad <= 0` y `[]` si el producto no existe.
`productos_bajo_minimo` reutiliza la lógica del reporte de reposición (`factor` de `configuracion`).

No existen herramientas de escritura, ni `ejecutar_sql`, ni herramientas que publiquen layouts.
`tests/test_mcp_server.py` lista las herramientas y comprueba que el conjunto es exactamente el de
esta tabla y que ningún parámetro se llama `sql`, `query` o `consulta_sql`.
