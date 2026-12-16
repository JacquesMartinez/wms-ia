# UX/UI – pantallas Login, Dashboard, Usuarios, Asistente IA, Registrar movimiento, Almacén 3D y Revisión del modelo 3D

Principios: operario de pie o con tablet, botones grandes (alto mínimo ~48 px), pocos clics,
estados de carga, vacío y error en cada vista, mensajes del backend en español.

## Login
- Campos usuario (se normaliza a minúsculas) y contraseña; el error del backend (401) se muestra bajo el formulario.
- Sesión (token y usuario) en `localStorage` (`wms_token`, `wms_usuario`). Cualquier 401 fuera del login cierra la sesión y lleva a `/login`.
- Tras ingresar se vuelve a la ruta que se intentó abrir (o `/`).

## Rutas y menú
- Sin sesión toda ruta redirige a `/login`. Rutas por rol según `src/auth/permissions.ts`; sin permiso se muestra "Acceso denegado" dentro del Layout.
- Cabecera: nombre y rol del usuario, botón "Cerrar sesión". Enlaces "Dashboard", "Asistente IA" y "Almacén 3D" (todos; permiso `almacen3d`), "Registrar movimiento" (admin, supervisor, operario; consulta ve Acceso denegado por URL); "Revisión del modelo 3D" y "Usuarios" (solo admin).

## Usuarios (solo admin)
- Tabla (usuario, nombre, rol, activo, creado), filtros por rol y estado, paginación de 10 con Anterior/Siguiente.
- "Nuevo usuario" (usuario, nombre, contraseña 8..72, rol) y "Editar" (nombre y rol) usan el mismo formulario en línea; errores 409/422 se muestran dentro del formulario.
- Los 422 de validación se muestran como "Campo: motivo". Al abrir la app y tras editar al propio usuario se revalida con `GET /auth/me` (rol degradado o 401 cierran el acceso).
- Activar/desactivar pide confirmación; un 409 (p. ej. último administrador activo) se muestra sobre la tabla.

## Dashboard (todos los roles, ruta `/`, HU-15..HU-17, AC-24..AC-28)
- Es la página de inicio tras el login. Solo lectura: sin botones de acción, igual para admin, supervisor, operario y consulta.
- Tarjetas: ocupación general (borde/fondo según el `color` RN-11 que calcula el backend: verde < 70 %, amarillo 70–90 %, rojo > 90 %; % con 1 decimal), productos bajo mínimo (rojo si > 0) y movimientos de hoy.
- Barras (Recharts) de ocupación por zona coloreadas por RN-11; tooltip con % y kg/m³ (carga / capacidad). Debajo, lista textual equivalente (accesible y útil en tablet sin hover).
- Tabla roja de alertas (SKU, producto, stock total, mínimo, faltante) y tabla de los 10 últimos movimientos (fecha local, tipo, producto, cantidad, origen/destino como "Zona › Pasillo › Estante › Nivel", usuario).
- Estados: cargando (`role=status`), error con mensaje del backend y "Reintentar", y vacío por sección.
- Actualización: la query `['dashboard']` se refresca al montar y al volver el foco a la pestaña; sin polling (el polling de 3 s es solo respaldo del 3D, AC-81). Quien registre un movimiento desde la app debe invalidar `CLAVE_DASHBOARD`. La actualización en vivo del dashboard por `alerta_stock` queda fuera del PR 14: el evento solo lo invalida.

## Asistente IA (todos los roles, ruta `/asistente`, HU-23/HU-24, AC-38..AC-41)
- Chat con historial de la sesión (en memoria; se envían como máximo los últimos 10 mensajes en `historial`), campo de texto grande (máx. 1000 caracteres, contador) y botón Enviar de 48 px.
- Estado vacío: tres preguntas de ejemplo como botones que se envían al pulsarlas.
- Bajo cada respuesta: "Consulté: <herramientas>" (nombres sin repetir) y, si `nivel_ids` no está vacío, el botón "Ver en 3D".
- "Ver en 3D" navega a `/almacen/3d?niveles=6,20` (los `nivel_ids` de la respuesta, ver "Almacén 3D"); el botón está siempre habilitado.
- Estados: "Consultando el inventario…" mientras espera; 503 "El asistente no está disponible en este momento, intenta de nuevo"; 429 muestra el mensaje del backend; 401 cierra la sesión como en el resto de la app.

## Almacén 3D (todos los roles, ruta `/almacen/3d`, issues #29, #31, #33, #34 y #37, AC-42..AC-50, AC-63, AC-75, AC-76, AC-81)
- Menú "Almacén 3D" para admin, supervisor, operario y consulta (permiso `almacen3d`). La página y three.js se cargan con `React.lazy`: no van en el bundle inicial.
- Solo lectura para todos: no hay botones de acción (registrar, ajustar, publicar) y el rol consulta ve exactamente lo mismo que los demás. Los únicos controles son "Restablecer vista", "Ver todo el almacén", "Quitar resaltado" y "Cerrar" del panel.
- Se dibuja SOLO el layout publicado (`GET /almacen/layout`): piso largo x ancho con muros bajos, entrada, zonas, pasillos, estantes (postes y largueros visibles) y una caja por nivel (una instancia por nivel). Etiquetas "Zona A" y "Pasillo P1" (códigos de `GET /ubicaciones/arbol`; si no cargan, el id). Centro/esquina y rotación según specs/almacen-3d.md §3.1; la geometría pura vive en `src/almacen3d/geometria.ts`.
- Color por nivel con el `color` de `GET /almacen/estado` (RN-11; el frontend no recalcula umbrales). Sin dato = gris. Leyenda sobre el visor: menos de 70 %, 70-90 %, más de 90 %, sin dato (y "Resaltado" si hay niveles resaltados).
- Navegación: arrastrar gira, rueda acerca, clic derecho mueve; teclado con el visor enfocado: flechas mueven, Mayús + flechas giran, `+`/`-` acercan. El objetivo de la cámara no sale del almacén y no baja del piso. "Restablecer vista" vuelve al encuadre inicial (todo el almacén, o los niveles resaltados si los hay).
- Clic en un nivel: panel lateral (debajo del visor en pantallas chicas) con la ubicación "Zona › Pasillo › Estante › Nivel", % de ocupación (color RN-11), kg y m³ usados/total, contenido y últimos 5 movimientos (`GET /ubicaciones/niveles/{id}`). Estados: "Cargando detalle…", error con "Reintentar", "Este nivel está vacío.", "Todavía no hay movimientos en este nivel.". Clic en el vacío cierra el panel. Al pasar el puntero se ve "Estante E1 › Nivel 3".
- `?niveles=6,20`: resalta esos niveles (contorno fucsia pulsante), la cámara los encuadra, aviso "Resaltando N niveles" con "Quitar resaltado" y "Ver todo el almacén" en el visor. Los ids que no están en el layout se descartan; si ninguno está, "Ninguno de los niveles pedidos aparece en el modelo 3D publicado." El componente `Visor3D` recibe `resaltados: number[]` (PR 15: búsqueda y sugerencias).
- Sin layout publicado: aviso azul con el `mensaje` del backend (no es un error), sin montar el Canvas y sin pedir el estado. Carga: "Cargando el almacén…". Error del layout: mensaje con "Reintentar". Error del estado: aviso ámbar con "Reintentar" y el visor se sigue dibujando sin colores. Si el navegador no tiene WebGL, el visor muestra un aviso y la página sigue usable.
- Solo admin: aviso ámbar "Layout desactualizado: genera uno nuevo" (de `GET /almacen/layout/sincronizacion`, que da 403 a los demás roles y por eso solo el admin la pide) con enlace a la revisión.
- En vivo (P-21): `GET /almacen/eventos` por `fetch` con streaming y cabecera Authorization. `inventario` invalida `['almacen-estado']` (y el detalle de los niveles afectados), `layout` recarga el layout, `alerta_stock` invalida el dashboard; `: ping` solo reinicia el vigilante de silencio (70 s sin datos = conexión muerta). Reconexión con espera 1, 2, 5, 10 y máx. 30 s; al reconectar una sola petición de estado. Si `layout_version` del estado es mayor que la dibujada se recarga el layout; con la misma versión solo cambian los colores (la geometría no se reconstruye). `refetchInterval: 3000` solo mientras el SSE no esté conectado; con SSE conectado no hay polling. Al desmontar se cierra la conexión.
- Indicador discreto junto al título: "En vivo" (verde), "Conectando…" o "Reconectando…" (ámbar).

## Registrar movimiento (admin, supervisor, operario; ruta `/movimientos/nuevo`, HU-21..HU-22, AC-34..AC-37)
- Tipo ENTRADA / SALIDA / TRASLADO (botones de 48 px), buscador de producto por nombre o SKU (`GET /productos?q=`, mínimo 2 caracteres), cantidad y selectores de ubicación con la ruta "Zona › Pasillo › Estante › Nivel". Destino: `GET /ubicaciones/niveles` (activos). Origen: ubicaciones con stock del producto (`GET /stock/productos/{id}`), con la cantidad disponible.
- "Registrar" hace `POST /movimientos`; el error del backend (400 RN-01/RN-03, 422) se muestra tal cual; éxito: "Movimiento #N registrado".
- "Sugerir con IA" (ENTRADA, y TRASLADO con origen elegido; requiere producto y cantidad): `POST /ia/sugerir-ubicacion`. Hasta 3 tarjetas con ruta, justificación y ocupación resultante, y una marca de `fuente` ("Sugerencia de la IA" o "Respaldo automático"). Confirmar llama a `/ia/sugerencias/{id}/confirmar` con ese `nivel_id` (RN-07: solo entonces se crea el movimiento); Ignorar llama a `/ignorar` y cierra las tarjetas. `propuestas` vacío muestra el `mensaje`; un 409 se muestra como "No se pudo confirmar: ...".
- Estados: "La IA está buscando ubicaciones…", error y vacío. Tras registrar o confirmar se invalidan `['dashboard']` y `['stock']`.
- Para el 3D (PR 14): el `id` de la sugerencia queda en `data-sugerencia-id` y los niveles en `data-nivel-id` de cada tarjeta.

## Revisión del modelo 3D (solo admin; ruta `/almacen/revision`, HU-27..HU-29, AC-50..AC-54, AC-78)
- Permiso `revision3d` (solo admin, RN-09); los demás roles ven Acceso denegado y no ven el enlace.
- Banner ámbar si `GET /almacen/layout/sincronizacion` trae `desactualizado` (texto del `mensaje`: "Layout desactualizado: genera uno nuevo").
- Tarjeta del layout publicado y del borrador (versión, origen IA/Determinista/Manual, fechas, `valido`), con **Errores** en rojo (bloquean) y **Advertencias** en ámbar: código, mensaje y nivel/estante/pasillo/zona cuando vienen.
- Borrador: vista 3D del borrador con el mismo visor del Almacén 3D (carga diferida con `React.lazy`, "Cargando vista 3D…", sin colores de ocupación ni panel de detalle), "Publicar" (deshabilitado si hay errores; el 422 `{detail: {mensaje, errores}}` y el 403 se muestran en español) y "Descartar" con confirmación (`DELETE /borrador`). Sin borrador, `GET /borrador` da 404 y se muestra el estado vacío.
- "Generar con IA": instrucciones opcionales (máx. 500) y "La IA está proponiendo el layout…" (puede tardar ~60 s); el 409 (ya hay borrador) y el 422 se muestran como alerta.
- Versiones paginadas (10) con estado; al pulsar una se abre su detalle en solo lectura (`GET /almacen/layout/{id}`).
- Tras generar, publicar o descartar se invalida `['layout']`.
