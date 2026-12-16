# Ciclo automático de PRs

PRS_A_EJECUTAR: 3 al 10

Ejecuta el ciclo de abajo para cada PR de PRS_A_EJECUTAR, en orden y de uno en uno. Al terminar un PR empieza el siguiente sin preguntarme. Detente solo en los casos de la sección "Cuándo detenerte".

El trabajo termina con el PR 10. Los PR 11 al 16 (MCP y chat, sugerencia de IA, layout, visor 3D, búsqueda 3D y resto del frontend) los dirijo yo a mano, paso a paso: no los empieces ni adelantes su código.

Es un proyecto universitario: un sistema de almacén con backend, frontend, visor 3D y asistente de IA. Mi profesor va a revisar el historial de GitHub, así que cada issue debe quedar enlazado al código que lo resuelve, y debe distinguirse lo que hizo la IA de lo que hice yo.

Tú coordinas. Delega la programación en los subagentes del proyecto que indica cada PR y pídeles un resumen corto, para que tu contexto alcance hasta el último PR.

## Antes del primer PR

1. Lee CLAUDE.md y las specs. Averigua ahí o en el repo cómo se levantan el proyecto y las pruebas.
2. Comprueba que `gh auth status` funciona, que no hay cambios sin guardar y que las pruebas actuales pasan en la rama principal.
3. Comprueba que los PR 1 (#42) y 2 (#43) están fusionados. Si falta alguno, detente y dímelo.
4. Comprueba que las specs ya incluyen los "Cambios a las specs" de abajo. Si faltan, agrégalos en la rama `docs/specs-v2` con analista-pm y arquitecto, abre ese PR y fusiónalo antes de programar.

GitHub es el registro del avance. Al empezar o retomar, mira qué PRs ya están fusionados y sáltalos. Si hay uno abierto o una rama a medias, continúa desde ahí en vez de empezar de nuevo.

## El ciclo de cada PR

1. **Preparar.** Actualiza la rama principal y crea la rama del PR. Lee cada issue con `gh issue view <n>` y la parte de las specs que le toca. Haz una lista de criterios de aceptación por issue.
2. **Programar.** Delega en los agentes indicados. Dales el encargo, los criterios y las rutas de las specs. Si participan backend y frontend, primero va el backend, para que el frontend use el contrato real de la API.
3. **Probar.** Cada criterio de aceptación necesita al menos una prueba automática. Los endpoints protegidos llevan pruebas de 401 y de 403 por rol. Ejecuta todas las pruebas, no solo las nuevas. Si hay interfaz, compila el frontend y abre la pantalla para comprobar que funciona.
4. **Revisar.** Pide a un subagente que no haya programado este PR que compare el diff con los criterios y las specs. Corrige los errores reales que encuentre y repite las pruebas.
5. **Abrir el PR.** Haz commits pequeños con el prefijo de IA definido en CLAUDE.md (si no hay ninguno, usa `[ai]`). Sube la rama y abre el PR con esta descripción:
   - Qué cambia, en dos o tres frases.
   - Una línea `Closes #n` por cada issue, con la palabra Closes repetida en todas.
   - Una tabla de issue, criterio y prueba que lo cubre.
   - El resultado real de las pruebas.
   - Las decisiones que tomaste porque las specs no las definían.
6. **Comprobar.** Si el repo tiene CI, espera con `gh pr checks --watch`. Si todavía no tiene (llega con el #48), valen las pruebas locales del paso 3.
7. **Fusionar.** Si las pruebas y la revisión están bien, fusiónalo sin esperar mi aprobación con `gh pr merge --merge --delete-branch`. No uses squash, porque borraría la diferencia entre mis commits y los de la IA.
8. **Cerrar.** Comprueba que los issues quedaron cerrados y que las pruebas pasan en la rama principal. Actualiza el AI log si el proyecto lo tiene. Escríbeme una línea: `PR 7 fusionado · #13–#18 cerrados · 64 pruebas pasan · sigue el PR 8`.

Cierra un issue solo si todos sus criterios se cumplen. Si uno queda incompleto, quita su `Closes`, deja un comentario en el issue con lo que falta y avísame.

## Evidencia humana

Los commits `[human]` y los comentarios de aprobación son la prueba de mi trabajo, así que tienen que ser míos. No crees commits `[human]`, no escribas comentarios como si fueras yo y no apruebes PRs en mi nombre.

Puedo subir commits a la rama principal o a la de un PR mientras trabajas. Antes de fusionar y al empezar cada PR, trae los cambios remotos, conserva los míos y repite las pruebas si hubo alguno.

## Cuándo detenerte

- Las pruebas siguen fallando después de tres intentos de arreglo con enfoques distintos. Deja el PR en borrador y cuéntame qué probaste.
- Las specs, el issue y este prompt se contradicen en una regla de negocio.
- Necesitas una clave, una cuenta, un servicio de pago o borrar datos que no creaste tú.

No desactives ni debilites pruebas para que pasen, y no hagas push directo ni forzado a la rama principal. Los demás detalles decídelos tú y anótalos en la descripción del PR.

## Cambios a las specs

Agrégalos todos a las specs, aunque algunos se programen después del PR 10.

- **#16 HU-12:** PUT, PATCH y DELETE sobre `/movimientos/{id}` responden 405. Se prueba en `test_movimientos.py`.
- **#39 HU-38 y #40 HU-39:** tabla `configuracion` de una sola fila, editable por el admin: `factor_reposicion` (por defecto 2, mínimo 1), `ancho_min_pasillo_m` (por defecto 2,5) y `ventana_rotacion_dias` (por defecto 30). Cantidad a reponer = stock_minimo × factor_reposicion − stock_actual.
- **#34 HU-30:** el 3D se actualiza por SSE en `GET /api/v1/almacen/eventos`. El polling cada 3 s queda solo como respaldo.
- **#38 HU-37:** cada layout guarda `estructura_hash`, un hash de zonas, pasillos, estantes y niveles con sus medidas. Si la estructura actual no coincide con la del layout publicado, el admin ve "Layout desactualizado: genera uno nuevo".
- **#41 HU-40:** `GET /almacen/layout/versiones` y `GET /almacen/layout/{id}` muestran las versiones archivadas en solo lectura.
- **#37 HU-36 y #12 HU-08:** el rol consulta ve el 3D y la disponibilidad sin botones de acción. El backend responde 403 si intenta una acción.
- **#26 HU-22:** la sugerencia de la IA se puede ignorar. `ia_consultas` registra si fue aceptada o ignorada.

## Encargos por PR

**PR 3 · `feature/auth-roles` · #7, #8 · backend-dev**
Login `POST /api/v1/auth/login` con JWT, `GET /auth/me` y la dependencia `require_roles(*roles)`. Contraseñas con bcrypt. Pruebas de 401 y de 403 por rol para cada endpoint de escritura existente.

**PR 4 · `feature/usuarios` · #5 · backend-dev, ux-frontend**
CRUD de usuarios solo para admin: crear, editar rol y desactivar. Pantalla Usuarios, y la de Login si todavía no existe.

**PR 5 · `feature/almacen-config` · #6, #39, #40 · backend-dev**
Tabla `almacen` con medidas y entrada. CRUD de zonas, pasillos, estantes y niveles con medidas y capacidades, solo admin. `GET /ubicaciones/arbol` con % de ocupación. Tabla `configuracion` y `GET/PUT /configuracion`, solo admin.

**PR 6 · `feature/productos` · #9, #10, #11, #12 · backend-dev**
CRUD de productos con SKU, unidad, dimensiones, peso y stock mínimo. PATCH del stock mínimo para admin y supervisor. Búsqueda `?q=` por nombre o SKU, con stock total y ubicaciones (zona › pasillo › estante › nivel). Solo lectura para el rol consulta.

**PR 7 · `feature/movimientos` · #13, #14, #15, #16, #17, #18 · backend-dev**
`POST /movimientos` para ENTRADA, SALIDA y TRASLADO, aplicando RN-01 a RN-05 en una transacción con FOR UPDATE. PUT, PATCH y DELETE sobre `/movimientos/{id}` → 405. `POST /movimientos/{id}/corregir` (supervisor y admin) crea un AJUSTE con motivo y `movimiento_ref_id`. `GET /movimientos` con filtros por producto, ubicación, usuario, tipo y fechas. Incluye una prueba con dos salidas simultáneas del mismo stock.

**PR 8 · `feature/45-seed` · #45 · backend-dev**
`app/seed.py`: 4 usuarios demo (uno por rol), almacén de 40 × 25 × 8 m, 3 zonas, 6 pasillos, 18 estantes, 54 niveles, 60 productos automotrices y de retail, 30 días de movimientos para la rotación ABC, al menos 5 productos bajo mínimo, niveles en los tres colores y un layout publicado.
La tabla de layouts llega en el PR 13. Si todavía no existe, no la crees: entrega el resto del seed, usa `Refs #45` en vez de `Closes #45` y comenta en el issue que falta el layout publicado.

**PR 9 · `feature/dashboard` · #19, #20, #21 · backend-dev, ux-frontend**
`GET /dashboard`: ocupación general y por zona, productos bajo mínimo (la alerta aparece apenas un movimiento deja el producto bajo el mínimo) y últimos 10 movimientos. Pantalla Dashboard.

**PR 10 · `feature/reportes` · #22, #23, #24 · backend-dev**
`GET /reportes/disponibilidad` y `/reportes/reposicion` con `?formato=json|csv|xlsx|pdf`. Reposición con la fórmula de `factor_reposicion`. Devuelve el tiempo de generación.

## Pantallas

En este tramo solo se hacen estas tres. Las demás llegan en los PR 11 al 16; hasta entonces, sus funciones se prueban por la API.

| Pantalla | Roles | Contenido |
|---|---|---|
| Login | Todos | Email y contraseña; guarda el token y el rol |
| Dashboard | Todos | Tarjetas: ocupación %, productos bajo mínimo, movimientos de hoy; barras de ocupación por zona; tabla de alertas en rojo; últimos movimientos |
| Usuarios | Admin | Tabla y formulario de usuarios |

## Al terminar

Cuando el PR 10 esté fusionado, detente y dame:
- una tabla con cada PR, su enlace, los issues cerrados y lo que quedó pendiente;
- si el #45 sigue abierto, un recordatorio de que se cierra en el PR 13;
- tres a cinco puntos concretos que valga la pena que revise o ajuste yo mismo (una regla de negocio, un mensaje de error, un detalle de UI), con el archivo y el PR de cada uno;
- lo que conviene saber antes de empezar el PR 11 a mano: cómo levantar el proyecto, qué endpoints y servicios ya existen y qué decisiones tomaste que afecten al chat.