# Reglas de negocio (RN-01 a RN-12)

Fuente: `CLAUDE.md` (enunciados literales), `specs/outcome.md`, `specs/acceptance-criteria.md` y
decisiones del director registradas en `specs/backlog.md` (2026-12-14).
Este archivo **detalla** las reglas; no cambia su sentido. Las ambigüedades detectadas (P-01 a
P-18) las resolvió el director el 2026-12-14 y las decisiones P-19 a P-25 son del 2026-12-15
(reemplazan a las anteriores donde chocan): ver [Decisiones tomadas](#decisiones-tomadas).

Documentos relacionados: `specs/data-model.md` (restricciones de BD), `specs/api.md`
(endpoints, matriz de roles y formato de errores), `specs/architecture.md` (capas y ADR).

## Convenciones

- **Capas de validación** (de afuera hacia adentro):
  1. **Schema** Pydantic v2 en `app/schemas/` (forma de los datos) -> HTTP 422.
  2. **Dependencia de rol** `require_roles(...)` en `app/deps.py` -> HTTP 401/403.
  3. **Servicio** en `app/services/` (regla de negocio, con datos de la BD) -> HTTP 400/404/409.
  4. **Base de datos** (CHECK, UNIQUE, FK, índices parciales, trigger): última defensa; si una
     restricción salta, el servicio tiene un bug. Se traduce a HTTP 409/500 y se registra en log.
- **Códigos HTTP** (decisión P-01):
  - `400` violación de regla de negocio de inventario (RN-01, RN-03, AJUSTE inválido), tal como
    piden AC-14, AC-17 y AC-20.
  - `409` **solo** conflictos de estado o unicidad (SKU/usuario duplicado, segundo borrador,
    movimiento ya ajustado, sugerencia ya confirmada, cambio de estructura o producto que dejaría
    un nivel por encima de su capacidad, P-12).
  - `422` datos inválidos o incompletos (Pydantic) y layout inválido (RN-10, AC-51).
  - `403` rol sin permiso; `401` sin token o token vencido; `404` recurso inexistente;
    `405` método no permitido: editar o borrar movimientos, para **todos** los roles (P-06).
- **Cantidades**: `NUMERIC(14,3)` en inventario, movimientos y sugerencias (P-09). Si el producto
  tiene `permite_decimales = false`, una cantidad con decimales da 422
  `"Este producto solo admite cantidades enteras"`.
- **Formato del error**: `{"detail": "<mensaje en español>"}`. Los 422 de Pydantic se
  traducen con un manejador global a `{"detail": "Datos inválidos", "errores": [{"campo", "mensaje"}]}`
  con mensajes en español (ver `specs/api.md`, sección Errores).
- Los mensajes de esta tabla son el texto exacto que deben usar el backend y las pruebas.
  Las llaves `{...}` se rellenan con datos reales.

## Resumen

| RN | Regla (CLAUDE.md) | Capa principal | HTTP | AC |
|---|---|---|---|---|
| RN-01 | El stock nunca queda negativo | `movimiento_service` + CHECK `inventario.cantidad >= 0` | 400 | AC-13, AC-14, AC-20, AC-23, AC-58 |
| RN-02 | Traslado con origen distinto de destino | Schema + CHECK en `movimientos` | 422 | AC-16 |
| RN-03 | No se supera la capacidad (kg y m³) de un nivel | `movimiento_service` / `capacidad_service` | 400 (409 en cambios de estructura/producto) | AC-10, AC-17, AC-20, AC-35, AC-59, AC-60 |
| RN-04 | Movimientos inmutables (solo INSERT) | Sin rutas PUT/PATCH/DELETE + trigger PG | 405 | AC-19, AC-20, AC-61 |
| RN-05 | Todo movimiento guarda usuario, fecha UTC, origen/destino | Servicio (usuario del JWT, fecha del servidor) + CHECK | 422 | AC-12, AC-13, AC-15, AC-18, AC-36, AC-57, AC-58 |
| RN-06 | Alerta si stock total < stock_minimo | `alerta_service` (consulta calculada) | n/a | AC-25, AC-26, AC-27, AC-31, AC-56 |
| RN-07 | La IA sugiere; el movimiento se crea solo al confirmar | `sugerencia_service` (sin efectos) + endpoint de confirmación | 403/409 | AC-34, AC-35, AC-36, AC-37, AC-46, AC-57, AC-70 |
| RN-08 | Rol consulta no escribe nada | `require_roles` + guardia global de escritura | 403 | AC-04, AC-05, AC-21, AC-36, AC-65, AC-72, AC-73 |
| RN-09 | Layout lo propone la IA, solo admin publica; máx. 1 publicada y máx. 1 borrador | `layout_service` + índices únicos parciales | 403/409/404 (sin publicada: 200 con aviso) | AC-42, AC-52, AC-53, AC-54, AC-64, AC-65, AC-66, AC-74, AC-76 |
| RN-10 | Layout válido: cada nivel 1 vez, dentro de límites, sin solapes | `validar_layout()` en `layout_service` | 422 | AC-43, AC-51, AC-54, AC-55, AC-68, AC-69, AC-71 |
| RN-11 | Colores: verde < 70 %, amarillo 70-90 %, rojo > 90 % | `ocupacion_service.color_ocupacion()` | n/a | AC-24, AC-45 |
| RN-12 | Solo supervisor/admin corrigen con AJUSTE que referencia al original + motivo | Schema + `require_roles` + `movimiento_service.ajustar()` | 403/422/404/409/400 | AC-20, AC-21, AC-61, AC-62 |

---

## RN-01 El stock nunca queda negativo

**Enunciado.** Ningún movimiento (SALIDA, TRASLADO, AJUSTE ni confirmación de sugerencia) puede
dejar negativa la cantidad de un producto en un nivel (`inventario.cantidad`). Como el stock total
es la suma por niveles, tampoco puede quedar negativo el total.

**Justificación.** Un stock negativo no existe físicamente; si el sistema lo permite, deja de
reflejar el almacén real y rompe la trazabilidad (outcome: "información confiable").

**Dónde se valida.**
- `app/services/movimiento_service.py`, función `_descontar(db, producto_id, nivel_id, cantidad)`:
  dentro de la transacción del movimiento, lee la fila de `inventario` con `SELECT ... FOR UPDATE`
  (bloqueo de fila; los niveles involucrados se bloquean en orden ascendente de `nivel_id` para
  evitar interbloqueos) y rechaza si `cantidad_actual - cantidad < 0`.
- Aplica a: SALIDA (origen), TRASLADO (origen), AJUSTE (el nivel del que el inverso descuenta) y
  a traslados sucesivos: cada uno se valida contra el stock vigente en ese momento (AC-14).
- BD: `CHECK (cantidad >= 0)` en `inventario` (defensa final; si salta, la transacción se revierte).
- Si no existe fila de inventario para (producto, nivel), el disponible es 0.
- Las cantidades son `NUMERIC(14,3)` (`Decimal` en Python, nunca `float`); la comparación es exacta.

**Error.** `400` -
`"Stock insuficiente en la ubicación de origen: disponible {disponible}, solicitado {cantidad}"`.

**Criterios de aceptación.** AC-13, AC-14, AC-20 (AJUSTE que dejaría stock negativo), AC-23
(coherencia stock = suma de movimientos), AC-58 (salida de 2,501 sobre 2,500 -> 400).

## RN-02 Un traslado requiere origen distinto de destino

**Enunciado.** En un movimiento TRASLADO, `origen_nivel_id` y `destino_nivel_id` son obligatorios
y deben ser distintos.

**Justificación.** Un traslado al mismo nivel no cambia nada físicamente pero ensucia el historial
y puede ocultar errores de captura.

**Dónde se valida.**
- Schema `TrasladoCreate` (`app/schemas/movimiento.py`), `model_validator(mode="after")`.
- BD: `CHECK` en `movimientos` (`tipo <> 'TRASLADO' OR origen_nivel_id <> destino_nivel_id`), y el
  mismo principio para un AJUSTE que tenga ambos niveles (el inverso de un traslado válido siempre
  los tiene distintos).

**Error.** `422` - `"La ubicación de origen y la de destino deben ser distintas"`.
(AC-16 admite 400 o 422; se elige 422 porque se detecta sin consultar la BD.)

**Criterios de aceptación.** AC-16.

## RN-03 No se supera la capacidad (kg y m³) de un nivel

> Bloqueo: producto -> inventario -> niveles, por id ascendente (ver `architecture.md`, "Orden de
> bloqueo global"). Al cambiar peso o medidas de un producto (P-12) solo se rechaza si la carga del
> nivel aumenta; reducirlos se permite siempre.

**Enunciado.** Tras cualquier movimiento que agregue mercancía a un nivel (ENTRADA, destino de
TRASLADO, AJUSTE que suma, confirmación de sugerencia), la carga del nivel no puede superar su
`capacidad_kg` **ni** su `capacidad_m3`. Llegar exactamente al 100 % está permitido.

**Cálculo.**
- `carga_kg(nivel) = Σ inventario.cantidad × productos.peso_kg`
- `carga_m3(nivel) = Σ inventario.cantidad × productos.volumen_m3`
  (`volumen_m3 = largo_m × ancho_m × alto_m`; suma volumétrica simple, sin modelar acomodo).
- Se rechaza si `carga_kg + cantidad × peso_kg > capacidad_kg` o
  `carga_m3 + cantidad × volumen_m3 > capacidad_m3`.

**Justificación.** Sobrecargar un estante es un riesgo físico y vuelve inútil el mapa de ocupación
y las sugerencias de ubicación.

**Dónde se valida.**
- `app/services/capacidad_service.py`, `verificar_capacidad(db, nivel_id, producto, cantidad)`,
  llamada por `movimiento_service` dentro de la misma transacción, con el nivel destino bloqueado
  (`SELECT ... FOR NO KEY UPDATE` sobre `niveles`) para que dos entradas simultáneas no superen juntas la
  capacidad. Antes se bloquea la fila del producto (`FOR UPDATE` si el movimiento cambia el stock
  total: ENTRADA, SALIDA, AJUSTE; `FOR SHARE` en TRASLADO), con el orden global producto ->
  inventario -> niveles.
- `sugerencia_service` solo propone niveles con capacidad libre suficiente para la cantidad pedida
  (AC-35) y la confirmación vuelve a validar (la ocupación pudo cambiar entre sugerir y confirmar).
- Schema de nivel: `capacidad_kg > 0` y `capacidad_m3 > 0` (AC-10, 422).
- Cambios que invalidarían RN-03 sin un movimiento (P-12): `ubicacion_service` (reducir
  `capacidad_kg/m3` de un nivel) y `producto_service` (cambiar `peso_kg` o medidas de un producto
  con stock) recalculan la carga de los niveles afectados y rechazan el cambio si alguno quedaría
  por encima de su capacidad.

**Error.** `400` -
`"Capacidad excedida en el nivel {ruta}: {carga_nueva} kg de {capacidad} kg"` o
`"Capacidad excedida en el nivel {ruta}: {carga_nueva} m³ de {capacidad} m³"`
(`{ruta}` = "Zona A › Pasillo 1 › Estante E3 › Nivel 2").
Capacidad no positiva al crear/editar un nivel: `422` - `"La capacidad debe ser mayor que cero"`.
Cambio de capacidad, peso o medidas que excedería un nivel (P-12): `409` -
`"El cambio dejaría el nivel {ruta} por encima de su capacidad: {carga} {unidad} de {capacidad} {unidad}"`
(se informa el primer nivel excedido; el cuerpo incluye `niveles_excedidos: [id]`).

**Criterios de aceptación.** AC-10, AC-17, AC-20 (AJUSTE que supera capacidad), AC-35,
AC-59 (reducir capacidad bajo la carga -> 409), AC-60 (cambiar peso o medidas con stock -> 409).

## RN-04 Los movimientos son inmutables

**Enunciado.** La tabla `movimientos` solo admite INSERT. Ningún rol (ni admin) puede modificar ni
borrar un movimiento. Las correcciones se hacen con un movimiento inverso (AJUSTE, RN-12).

**Justificación.** Trazabilidad completa: el historial es la evidencia para explicar diferencias de
inventario (outcome, problema "No hay trazabilidad").

**Dónde se valida.**
- API: el router de movimientos no define PUT/PATCH/DELETE sobre `/api/v1/movimientos/{id}`;
  FastAPI responde 405. Un manejador global traduce el 405 a un mensaje en español.
- ORM: listeners `before_update` / `before_delete` de SQLAlchemy sobre el modelo `Movimiento`
  lanzan excepción (protege contra código propio que intente editar).
- BD (solo PostgreSQL): trigger `movimientos_inmutables` `BEFORE UPDATE OR DELETE` que hace
  `RAISE EXCEPTION`. Se crea en la migración de Alembic (no existe en SQLite de pruebas).
- `inventario` sí se actualiza: es la proyección del saldo, no el historial (ver data-model.md).

**Error.** `405` - `"Los movimientos no se pueden modificar ni eliminar; registre un AJUSTE"`.
Se usa 405 para **todos** los roles, incluido consulta (P-06): FastAPI resuelve la ruta y el método
antes de ejecutar las dependencias, así que la guardia de RN-08 nunca llega a ejecutarse. Las
pruebas esperan 405 en todos los casos: `tests/test_movimientos.py` prueba PUT, PATCH y DELETE
sobre `/api/v1/movimientos/{id}` y comprueba que el original no cambió (HU-12, P-19).

**Criterios de aceptación.** AC-19, AC-20 ("el original no cambia"), AC-61 (el historial conserva
original, AJUSTE y movimiento nuevo).

## RN-05 Todo movimiento guarda usuario_id, fecha (UTC), origen y/o destino

**Enunciado.** Cada movimiento guarda el `usuario_id` de quien lo registra, la fecha y hora en UTC,
la cantidad (> 0) y las ubicaciones según su tipo:

| tipo | origen_nivel_id | destino_nivel_id | movimiento_ref_id | motivo |
|---|---|---|---|---|
| ENTRADA | nulo | obligatorio | nulo | opcional |
| SALIDA | obligatorio | nulo | nulo | opcional |
| TRASLADO | obligatorio | obligatorio (≠ origen) | nulo | opcional |
| AJUSTE | inverso del original | inverso del original | obligatorio | obligatorio |

**Justificación.** Indicador I2: 100 % de los movimientos con usuario, fecha/hora, cantidad y
ubicación.

**Dónde se valida.**
- `usuario_id` se toma **siempre** del usuario autenticado (JWT), nunca del cuerpo de la petición.
  En la confirmación de una sugerencia es el usuario que confirma (AC-36).
- `fecha` la pone el servidor: `DEFAULT now()` en `timestamptz` (UTC). El cliente no puede enviarla
  (evita fechas retroactivas).
- Schemas por tipo (unión discriminada por `tipo`) exigen cantidad > 0 (máx. 3 decimales) y los
  niveles obligatorios (422). El servicio rechaza decimales si el producto tiene
  `permite_decimales = false` (422, P-09).
- BD: `NOT NULL` en `usuario_id`, `fecha`, `cantidad`; CHECK por tipo (tabla anterior).
- Nivel inexistente o inactivo: 404. Producto inexistente o inactivo: 404 (decisión del backend-dev, PR 7).
- Un AJUSTE ignora `activo` en el nivel que pierde stock; si el inverso devolvería stock a un nivel o
  producto inactivo -> 400 `"El nivel {id} está inactivo"` (decisión del backend-dev, PR 7).

**Error.**
- `422` - `"La cantidad debe ser mayor que cero"`, `"Este producto solo admite cantidades enteras"`,
  `"La entrada requiere un nivel de destino"`,
  `"La salida requiere un nivel de origen"`, `"El traslado requiere nivel de origen y de destino"`.
- `404` - `"Nivel {id} no encontrado"`, `"Producto {id} no encontrado"`.

**Criterios de aceptación.** AC-12, AC-13, AC-15, AC-18, AC-36, AC-57 (decimales en producto
entero -> 422), AC-58 (decimales permitidos, máx. 3).

## RN-06 Alerta cuando el stock total de un producto < stock_minimo

**Enunciado.** Un producto está "bajo mínimo" cuando `Σ inventario.cantidad` (todos los niveles)
`< productos.stock_minimo`. La alerta aparece en cuanto se cumple la condición y desaparece cuando
el stock total vuelve a ser `>= stock_minimo`. Con `stock_minimo = 0` nunca hay alerta.

**Justificación.** Indicador I3: cero quiebres de stock no detectados.

**Dónde se valida.**
- `app/services/alerta_service.py`, `productos_bajo_minimo(db)`: **se calcula en cada consulta**
  (no se guarda un estado de alerta), por lo que no puede haber productos bajo mínimo sin alerta ni
  alertas obsoletas (AC-26, AC-27).
- Mismo cálculo reutilizado por: dashboard, `GET /api/v1/alertas/stock-minimo`, reporte de
  reposición y la herramienta MCP `productos_bajo_minimo` (una sola implementación).
- Tras cada movimiento, si el producto cruza el umbral, se emite el evento SSE `alerta_stock`
  (aviso inmediato en pantallas abiertas; SSE es el mecanismo principal, P-21).
- Cantidad a reponer (AC-56, HU-38): `cantidad_sugerida = stock_minimo × factor_reposicion − stock_total`
  (`stock_total` = stock actual), calculada solo para productos bajo mínimo. `factor_reposicion`
  vive en la tabla `configuracion` (fila única, por defecto 2, solo el admin lo cambia con
  `PUT /configuracion`; P-20). Como `factor >= 1` (P-10) y `stock_total < stock_minimo`, el
  resultado siempre es > 0 (AC-31), coherente con RN-06: no hace falta `max(0, ...)`.
  Ejemplo: mínimo 10, factor 2, stock 4 -> reponer 16.

**Error.** No genera errores HTTP. Validaciones asociadas: `stock_minimo >= 0` (422, AC-08);
`factor_reposicion >= 1` (422 `"El factor de reposición debe ser mayor o igual a 1"`, P-10, P-20).

**Criterios de aceptación.** AC-25, AC-26, AC-27, AC-31, AC-56.

## RN-07 La IA sugiere ubicación; el movimiento solo se crea cuando el usuario confirma

**Enunciado.** Pedir una sugerencia de ubicación no modifica inventario ni crea movimientos. Solo
cuando un usuario con permiso de escritura confirma una de las propuestas se crea el movimiento
(ENTRADA, o TRASLADO si se indicó un origen), con el `usuario_id` de quien confirma.

**Justificación.** La IA puede equivocarse; el humano conserva el control y la responsabilidad
(outcome O5: "nunca mueve ni registra nada por su cuenta").

**Dónde se valida.**
- `app/services/sugerencia_service.py`, `sugerir()`: obtiene candidatos con capacidad suficiente
  (RN-03), pide al LLM ranking y justificación vía MCP (solo lectura), valida que cada `nivel_id`
  propuesto esté entre los candidatos y guarda la sugerencia (`sugerencias_ubicacion`,
  estado `pendiente`). No toca `inventario` ni `movimientos`.
- `confirmar()`: endpoint separado; crea el movimiento llamando a `movimiento_service` (mismas
  validaciones RN-01/03/05) y marca la sugerencia `confirmada` en la misma transacción.
- El servidor MCP no tiene herramientas de escritura (AC-40), así que el LLM no puede crear
  movimientos aunque lo intente.
- La sugerencia se puede **ignorar** (HU-22, P-25): `POST /ia/sugerencias/{id}/ignorar` la pasa a
  `ignorada` sin tocar inventario ni movimientos. `ia_consultas.resultado_sugerencia` registra el
  desenlace: `pendiente` al sugerir, `aceptada` al confirmar el movimiento, `ignorada` al ignorarla
  (misma transacción que el cambio de estado).
- Ranking determinista (ia-mcp.md sección 3): puntaje = 0,5 × afinidad ABC + 0,3 × espacio libre (1 − ocupación
  resultante) + 0,2 × cercanía a ubicaciones del mismo producto (1 mismo nivel, 0,7 mismo estante, 0,4 mismo pasillo,
  0,2 misma zona). Afinidad ABC: clase A = promedio de accesibilidad (nivel bajo) y cercanía a la entrada; clase C = su
  complemento; B = 0,5. **Hasta el layout publicado (PR 13) no hay distancia a la entrada**: se sustituye por la
  posición del nivel al ordenar por (zona, ruta), código más bajo = más cerca. Desempate: número de nivel, luego id.
- Sin niveles viables: respuesta 201 (la creación de la sugerencia) con `propuestas: []` y mensaje
  `"No hay ubicaciones con capacidad suficiente para {cantidad} {unidad_medida}"`; nunca se inventa una
  (AC-37).

**Error.**
- `403` - `"No tiene permisos para realizar esta acción"` (consulta que confirma, AC-36).
- `409` - `"La sugerencia ya fue confirmada o ignorada"`.
- `422` - `"El nivel elegido no forma parte de la sugerencia"`.
- `400` - errores RN-01/RN-03 si al confirmar ya no hay capacidad o stock.

**Criterios de aceptación.** AC-34, AC-35, AC-36, AC-37, AC-46, AC-57 (sugerencia con decimales
en producto entero -> 422), AC-70 (rotación ABC usada en el ranking).

## RN-08 El rol consulta no puede escribir nada (HTTP 403)

**Enunciado.** Un usuario con rol `consulta` recibe 403 en cualquier operación que cree, modifique o
elimine datos de negocio (productos, ubicaciones, movimientos, usuarios, layout, configuración,
sugerencias). Puede leer dashboard, reportes, stock, layout publicado y usar el chat.

**Justificación.** Compras/gerencia necesitan ver sin riesgo de alterar datos (indicador I6).

**Dónde se valida.**
- `app/deps.py`: `require_roles(*roles)` en cada endpoint de escritura según la matriz de
  `specs/api.md`.
- Defensa en profundidad: dependencia global `bloquear_escritura_consulta` en el router `/api/v1`
  que rechaza con 403 cualquier método POST/PUT/PATCH/DELETE de un usuario `consulta`, salvo una
  lista blanca explícita: `POST /auth/login` y `POST /ia/chat` (lectura conversacional, AC-04,
  AC-41; P-05). La fila de `ia_consultas` que genera el chat es auditoría escrita por el sistema.
- Consulta además: ve el historial de movimientos en solo lectura, no puede pedir sugerencias
  de ubicación (403) ni ver el borrador del layout (403) (P-07). El operario no ve reportes (403).
- Excepción de código: editar o borrar movimientos da 405 también para consulta (RN-04, P-06).
- Frontend (P-24, HU-08, HU-36): consulta ve el 3D y la disponibilidad sin botones de acción; si
  igual intenta una acción por la API, el backend responde 403. Ocultar botones no sustituye la
  validación del backend.
- `GET` y `PUT /configuracion` son solo del admin (403 para el resto, P-20).
- El rol se lee de la BD en cada petición (no solo del token), así un cambio de rol aplica de
  inmediato.

**Error.** `403` - `"No tiene permisos para realizar esta acción"`.

**Criterios de aceptación.** AC-04, AC-05, AC-21, AC-36, AC-65 (borrador solo admin), AC-72
(auditoría del chat), AC-73 (permisos resueltos en P-07). AC-05 exige una prueba que recorra la
matriz rol x endpoint completa (`tests/test_permisos.py`).

## RN-09 El layout 3D lo propone la IA y solo un admin lo publica

**Enunciado.** Los layouts 3D se generan como **borrador** (por la IA, por el generador determinista
de respaldo o editados por el admin). Solo un `admin` publica un borrador. Existe **como máximo una
versión publicada y como máximo un borrador** (P-03); al publicar, la publicada anterior pasa a
`archivado` (P-04): solo lectura, visible solo para el admin; restaurar una versión archivada queda
fuera del alcance por ahora. Si no hay ninguna publicada, la vista 3D muestra un **aviso** (no un
error) y no dibuja nada.

**Justificación.** El modelo 3D es la referencia visual de todos; un modelo erróneo hace perder
tiempo o lleva a la ubicación equivocada. La revisión humana evita alucinaciones de la IA.

**Dónde se valida.**
- `app/services/layout_service.py`: `proponer()` crea solo borradores; `publicar()` exige rol admin,
  revalida RN-10 y, en una transacción, archiva la publicada y publica el borrador.
- BD: índices únicos parciales en `modelos_3d`: uno `WHERE estado = 'publicado'` y otro
  `WHERE estado = 'borrador'` (garantiza "una publicada" y "máximo un borrador" incluso con
  peticiones simultáneas).
- Ninguna herramienta MCP publica ni escribe layouts.

**Error.**
- `403` - `"Solo un administrador puede publicar el layout"` (AC-52).
- `409` - `"Ya existe un borrador de layout; publíquelo o descártelo antes de crear otro"` (AC-53).
- Sin layout publicado **no es un error**: `GET /almacen/layout` responde `200` con
  `{publicado: false, layout: null, mensaje: "Aún no hay un modelo 3D publicado. Un administrador debe
  revisar y publicar una propuesta."}` y el frontend lo muestra como aviso (AC-42, AC-74; ver
  api.md, "Estados esperados del 3D").
- `404` - `"No hay un borrador de layout"` (endpoints del borrador, solo admin).
- `403` - borrador y versiones archivadas para supervisor, operario y consulta (AC-64, AC-65).

**Criterios de aceptación.** AC-42, AC-52, AC-53, AC-54, AC-64, AC-65, AC-66, AC-74, AC-76.

## RN-10 Un layout es válido solo si cada nivel registrado aparece exactamente una vez, dentro de los límites del almacén y sin solaparse con otro estante

**Enunciado.** `validar_layout(layout, estructura)` devuelve la lista de errores; el layout es válido
si está vacía:
1. Cada `nivel_id` activo registrado en `niveles` aparece **exactamente una vez** en el layout
   (`NIVEL_FALTANTE`, `NIVEL_DUPLICADO`); un `nivel_id` que no existe o está inactivo es
   `NIVEL_DESCONOCIDO`; un nivel bajo un estante que no es el suyo es `NIVEL_EN_OTRO_ESTANTE`.
2. El layout no agrega elementos: un estante, pasillo o zona no registrado es
   `ESTANTE_DESCONOCIDO`, `PASILLO_DESCONOCIDO` o `ZONA_DESCONOCIDA`.
3. Cada estante (su caja en planta, considerando `rotacion`) y su altura total quedan dentro de
   `almacen.largo × ancho × alto` (`FUERA_DE_LIMITES`).
4. Ningún par de estantes se solapa (intersección de cajas AABB en planta con área > 0)
   (`SOLAPE_ESTANTES`).
5. Validación estructural Pydantic del JSON (tipos, medidas > 0, ids únicos, referencias internas).

**Solo** estos nueve códigos y las fallas de esquema bloquean (decisión C-02, 2026-12-16). Todo lo
demás genera **advertencias no bloqueantes** (`advertencias`, no `errores`; P-15): estante que no
toca su pasillo (`ESTANTE_SIN_PASILLO`), pasillo más angosto que
`configuracion.ancho_min_pasillo_m` (por defecto 2,5 m, configurable por el admin, P-20;
`PASILLO_ANGOSTO`), entrada en el interior del almacén y no en su borde
(`ENTRADA_FUERA_DE_PERIMETRO`) y pasillo o zona fuera de la planta (`PASILLO_FUERA_DE_LIMITES`,
`ZONA_FUERA_DE_LIMITES`). No impiden publicar. Mensajes y fórmulas: specs/almacen-3d.md, sección 4.

**Justificación.** Indicador I7: 100 % de las ubicaciones representadas en su posición correcta;
un nivel faltante o duplicado engaña al operario.

**Dónde se valida.** `app/services/layout_service.py` (función pura `validar_layout`, probada sin
BD en `tests/test_layout_validacion.py`). Se ejecuta al proponer (para guardar `valido` y
`errores` en el borrador), al editar el borrador y de nuevo al publicar.

**Error.** `422` -
`{"detail": {"mensaje": "El layout no es válido", "errores": [{"codigo": "NIVEL_FALTANTE", "nivel_id": 7, "mensaje": "El nivel 7 (Zona A › Pasillo 1 › Estante E3 › Nivel 2) no aparece en el layout"}]}}`.
Al publicar un borrador inválido la versión publicada no cambia (AC-51).

**Layout desactualizado (AC-55, P-17, P-22).** Cada layout guarda `estructura_hash` (SHA-256 de
zonas, pasillos, estantes y niveles con sus medidas y las capacidades (kg y m³) de los niveles, más
las medidas y la entrada del almacén;
**no** incluye inventario ni `configuracion`). El publicado está desactualizado si el hash de la
estructura actual no coincide con el suyo o cambia el conjunto de niveles activos. En ese caso el
admin ve el aviso `"Layout desactualizado: genera uno nuevo"` (`GET /almacen/layout/sincronizacion`).

**Versiones (P-04, P-23, HU-40).** `GET /almacen/layout/versiones` lista al admin la publicada,
las archivadas y el borrador si existe (`version DESC`); `GET /almacen/layout/{id}` muestra
cualquiera de ellas en solo lectura. Las archivadas no se editan ni se restauran.

**Criterios de aceptación.** AC-43, AC-51, AC-54, AC-55, AC-68 (advertencias no bloqueantes),
AC-69 (ancho mínimo configurable), AC-71 (desactualizado por niveles o hash).

## RN-11 Colores de ocupación por nivel

**Enunciado.** `ocupacion(nivel) = max(carga_kg / capacidad_kg, carga_m3 / capacidad_m3) × 100`.
Color: **verde** si `< 70`; **amarillo** si `70 <= ocupacion <= 90` (bordes incluidos);
**rojo** si `> 90`. Un nivel vacío es verde (0 %).

**Justificación.** Detectar de un vistazo dónde hay espacio (outcome O7) con un criterio único en
dashboard, 3D y reportes.

**Dónde se valida.** Una sola función, `app/services/ocupacion_service.py::color_ocupacion(pct)`,
devuelve `"verde" | "amarillo" | "rojo"`. El backend envía el color ya calculado en
`GET /api/v1/almacen/estado` y en el dashboard; el frontend solo traduce color a material (no
recalcula umbrales). Redondeo (P-11): se clasifica sobre el porcentaje **redondeado a 1 decimal**
(`ROUND_HALF_UP`), el mismo que se muestra; p. ej. 69,96 % -> 70,0 % amarillo; 90,04 % -> 90,0 %
amarillo; 90,05 % -> 90,1 % rojo.

**Error.** No aplica.

**Criterios de aceptación.** AC-24, AC-45.

## RN-12 Solo el supervisor o el admin corrigen un movimiento, con un AJUSTE que referencia al original y lleva un motivo

**Enunciado.** Para corregir un movimiento se inserta un movimiento `AJUSTE` con
`movimiento_ref_id` (original) y `motivo` (texto no vacío). El AJUSTE es el **inverso** del
original: misma cantidad y producto, ubicaciones invertidas:

| original | AJUSTE generado |
|---|---|
| ENTRADA a D | descuenta de D (`origen = D`, `destino = nulo`) |
| SALIDA de O | devuelve a O (`origen = nulo`, `destino = O`) |
| TRASLADO O -> D | D -> O (`origen = D`, `destino = O`) |

El original no se modifica (RN-04). El inverso debe cumplir RN-01 y RN-03. No hay aprobación previa
de movimientos: el operario registra y se aplica de inmediato; el supervisor corrige después
(decisión 5 del director, AC-20).

**Justificación.** Corregir errores de captura sin perder historia.

**Dónde se valida.**
- Ruta `POST /movimientos/{id}/corregir`: el original es el `{id}` de la ruta. Schema `AjusteCreate`: solo `motivo` obligatorio
  (`min_length=3`, sin solo espacios) -> 422 (AC-21).
- `require_roles("admin", "supervisor")` -> 403 para operario y consulta (AC-21).
- `movimiento_service.ajustar()`: original inexistente -> 404; original de tipo AJUSTE -> 400;
  original ya ajustado -> 409 (índice único parcial en `movimientos.movimiento_ref_id`);
  inverso que viola RN-01/RN-03 -> 400 y no se inserta.
- Alcance (P-08): el inverso es siempre **total**, hay **un solo** AJUSTE por movimiento original y
  un AJUSTE **no** se ajusta. Para corregir una cantidad ("eran 8, no 10"): AJUSTE total y luego un
  movimiento nuevo con la cantidad correcta. La pantalla de corrección muestra esta ayuda.

**Error.**
- `403` - `"No tiene permisos para realizar esta acción"`.
- `422` - motivo ausente o menor de 3 caracteres.
- `404` - `"Movimiento {id} no encontrado"`.
- `400` - `"No se puede ajustar un movimiento de tipo AJUSTE"`; mensajes de RN-01 / RN-03.
- `409` - `"El movimiento {id} ya fue corregido por el ajuste {ajuste_id}"`.

**Criterios de aceptación.** AC-20, AC-21, AC-61 (total, único, no ajustable), AC-62 (ayuda en la
UI).

---

## Decisiones tomadas

Fecha: **2026-12-14**. Decidido por: **el humano (director del proyecto)**. Las 18 preguntas
abiertas del diseño inicial quedaron resueltas; P-09 y P-15 se aprobaron con cambios respecto a la
propuesta del arquitecto. P-19 a P-25 son del **2026-12-15** y reemplazan a las anteriores donde
chocan (P-02 por P-21; la ubicación de los parámetros de P-10, P-15 y P-16 por P-20). Ningún AC se
reescribió aquí: los conflictos con acceptance-criteria.md los ajusta el analista-pm.

| ID | Tema | Decisión final | Efecto |
|---|---|---|---|
| P-01 | Código HTTP de reglas de negocio | 400 para RN-01, RN-03 y AJUSTE inválido; 409 solo para conflictos de estado o unicidad. | Convenciones de este archivo, api.md, ADR-11; skills `crear-endpoint-fastapi` y `escribir-pruebas` corregidas (`test_salida_stock_insuficiente_devuelve_400`). |
| P-02 | Polling vs. SSE (**reemplazada por P-21**) | Solo SSE en `GET /api/v1/almacen/eventos`. Si se corta la conexión, el cliente se reconecta y pide el estado completo **una sola vez**; eso no es polling. | api.md (eventos), architecture.md (3.4, ADR-05), skill `escena-3d-almacen`. |
| P-03 | Versiones del layout | "Como máximo una publicada y como máximo un borrador". Sin publicada, el 3D muestra un aviso, no un error. | RN-09; api.md: `GET /almacen/layout` responde 200 `{publicado: false, layout: null, mensaje}` (decisión del arquitecto para cumplir AC-42/AC-74); skill `escena-3d-almacen`. |
| P-14 (detalle de API) | Ruta sin camino | Ver fila P-14. | `GET /almacen/ruta` responde 200 `{encontrada: false, motivo: "sin_camino", mensaje: "No se encontró una ruta por los pasillos"}` (AC-67), no 422. |
| P-04 | Estado `archivado` | Tercer estado, solo lectura y visible solo para el admin. Restaurar una archivada queda fuera del alcance. | data-model.md (`modelos_3d.estado`); api.md (`/almacen/layout/versiones` solo admin, sin endpoint de restaurar). |
| P-05 | Chat para consulta | Consulta puede usar `POST /ia/chat` (lista blanca). La fila de `ia_consultas` es auditoría del sistema. | RN-08; guardia `bloquear_escritura_consulta`. |
| P-06 | 403 vs. 405 en movimientos | 405 para todos los roles: FastAPI resuelve la ruta antes de ejecutar dependencias, así que consulta también recibe 405. Las pruebas esperan 405 siempre. | RN-04, RN-08; api.md; skill `escribir-pruebas`. |
| P-07 | Permisos no explícitos | (a) Operario no ve reportes (403). (b) Consulta ve el historial en solo lectura. (c) Consulta no pide sugerencias (403). (d) El borrador solo lo ve el admin. | Matriz de permisos de api.md (fuente de `tests/test_permisos.py`). |
| P-08 | Alcance del AJUSTE | Inverso siempre total; un solo ajuste por original; un AJUSTE no se ajusta. "Eran 8, no 10": AJUSTE total + movimiento nuevo con la cantidad correcta. Este flujo va en la ayuda de la UI. | RN-12; data-model.md (UNIQUE `movimiento_ref_id`); frontend: texto de ayuda en la pantalla de corrección. |
| P-09 | Tipo de cantidad (**cambio**) | `NUMERIC(14,3)` desde el inicio en inventario, movimientos y sugerencias. Campo `productos.permite_decimales` (por defecto false); si es false, una cantidad con decimales da 422 `"Este producto solo admite cantidades enteras"`. | data-model.md, api.md (schemas con `Decimal`), RN-01/RN-05, MCP. |
| P-10 | Factor de reposición | `factor >= 1`; si es menor, 422 `"El factor de reposición debe ser mayor o igual a 1"`. | RN-06; CHECK en `configuracion` (P-20); api.md. |
| P-11 | Redondeo de colores | Se clasifica sobre el porcentaje redondeado a 1 decimal, el mismo que se muestra. | RN-11; `ocupacion_service.color_ocupacion`. |
| P-12 | Cambios que invalidan RN-03 | Se rechaza con 409 informando qué nivel quedaría excedido. | RN-03; api.md (PATCH de niveles y productos). |
| P-13 | Posiciones | El admin registra jerarquía, medidas y entrada del almacén; la IA propone x, z y rotación en el borrador; el admin las revisa o edita antes de publicar. | data-model.md (sin posiciones en `estantes`); flujo de layout en architecture.md. |
| P-14 | Ruta más corta | Transitables: rectángulos de pasillo + franja libre desde la entrada; celdas bajo estantes bloqueadas; A* en grilla de 0,5 m (franja libre = pegada a la pared de la entrada hasta el primer estante, definida en `almacen-3d.md` sección 11; sin esquinas cortadas). Sin camino: se resalta la ubicación sin ruta con el aviso `"No se encontró una ruta por los pasillos"`. | api.md (`/almacen/ruta`), architecture.md (ADR-08), skill `escena-3d-almacen`. |
| P-15 | Validaciones extra del layout (**cambio**) | Advertencias no bloqueantes. El ancho mínimo de pasillo es configurable en `configuracion.ancho_min_pasillo_m` (antes `almacen`, movido por P-20; 2,5 m por defecto; retail con pasillos de 1,2 m no recibe advertencias falsas). | RN-10; data-model.md; api.md (`PUT /configuracion`); skill `escena-3d-almacen`. |
| P-16 | Rotación | Clasificación ABC por **unidades salidas** (suma de `cantidad` de los movimientos SALIDA; decisión del director, 2026-12-15) en una ventana de 30 días configurable en `configuracion.ventana_rotacion_dias` (antes `almacen.dias_rotacion`, P-20); sin historial = clase C. A = 20 % superior de salidas, B = 30 % siguiente, C = resto. | data-model.md; herramienta MCP `rotacion_producto`; ranking de sugerencias. |
| P-17 | Layout desactualizado | Desactualizado si cambia el conjunto de niveles activos o el `estructura_hash`. El hash incluye medidas del almacén y de la estructura (pasillos, estantes, niveles) y las capacidades (kg y m³) de los niveles (C-02), no el inventario. | RN-10; data-model.md; `GET /almacen/layout/sincronizacion`. |
| P-18 | Ejemplo de la skill | El ejemplo pasa a `test_ac_26_alerta_bajo_minimo`. | Skill `escribir-pruebas`. |
| P-19 | Editar/borrar movimientos (2026-12-15, #16 HU-12) | PUT, PATCH y DELETE sobre `/movimientos/{id}` responden 405; se prueba en `tests/test_movimientos.py`. Confirma P-06. | RN-04; api.md. |
| P-20 | Tabla `configuracion` (2026-12-15, #39 HU-38, #40 HU-39; **reemplaza** la ubicación de P-10, P-15 y P-16) | Tabla de una sola fila (`id = 1` con CHECK), editable solo por admin: `factor_reposicion` numeric(5,2) default 2, CHECK >= 1; `ancho_min_pasillo_m` numeric(4,2) default 2,5, CHECK > 0; `ventana_rotacion_dias` smallint default 30, CHECK 1..365. Salen de `almacen`; `dias_rotacion` se renombra `ventana_rotacion_dias`. `GET`/`PUT /configuracion` solo admin (403 resto; 422 en español por rango). Se elimina `/configuracion/reposicion`. Los servicios leen la fila directamente. Reponer = `stock_minimo × factor_reposicion − stock_actual`. | data-model.md (`configuracion`, `almacen`); api.md; RN-06, RN-08, RN-10; architecture.md (ADR-14); MCP `rotacion_producto`. |
| P-21 | SSE con polling de respaldo (2026-12-15, #34 HU-30; **reemplaza** P-02) | El 3D se actualiza por SSE en `GET /api/v1/almacen/eventos`. Polling de `GET /almacen/estado` cada 3 s **solo** mientras SSE no está disponible o falla; se apaga al reconectar. | api.md (SSE), architecture.md (3.4, ADR-05), skill `escena-3d-almacen`. AC-48 y AC-63 los ajusta el analista-pm. |
| P-22 | `estructura_hash` y aviso (2026-12-15, #38 HU-37; precisa P-17) | Cada layout guarda el hash de zonas, pasillos, estantes y niveles con sus medidas (el arquitecto mantiene también medidas y entrada del almacén porque son los límites de RN-10). Si no coincide con la estructura actual, el admin ve `"Layout desactualizado: genera uno nuevo"`. | RN-10; data-model.md; api.md (`/almacen/layout/sincronizacion` con `mensaje`). |
| P-23 | Versiones archivadas (2026-12-15, #41 HU-40) | `GET /almacen/layout/versiones` lista la publicada, las archivadas y el borrador si existe, y `GET /almacen/layout/{id}` (reemplaza `/versiones/{id}`) muestra cualquiera en solo lectura, solo admin (precisado por C-02). Confirma P-04. | api.md; RN-09. |
| P-24 | Consulta sin botones (2026-12-15, #37 HU-36, #12 HU-08) | Consulta ve el 3D y la disponibilidad sin botones de acción; el backend responde 403 si intenta una acción. Confirma RN-08. | api.md (matriz y nota de frontend); RN-08. |
| P-25 | Ignorar sugerencia (2026-12-15, #26 HU-22) | La sugerencia se puede ignorar con `POST /ia/sugerencias/{id}/ignorar` (reemplaza `/descartar`; estado `descartada` pasa a `ignorada`). `ia_consultas.resultado_sugerencia` (`pendiente\|aceptada\|ignorada`, solo tipo sugerencia) registra el desenlace; aceptada = al confirmar el movimiento. Diseño del arquitecto. | data-model.md (`ia_consultas`, `sugerencias_ubicacion`); api.md; RN-07. |
| P-26 | Ruta de corrección (2026-12-15, #17 HU-13) | La define el director: `POST /movimientos/{id}/corregir` (A S) crea el AJUSTE con `movimiento_ref_id = {id}` y `motivo`; reemplaza a `POST /movimientos/ajustes`. Un `{id}` inexistente da 404 (ya no hay 422 por "sin referencia"). | RN-12; api.md; AC-20, AC-21, AC-61, AC-62. |
| C-02 | Contradicciones del layout 3D resueltas por el director (2026-12-16, PR 13; C1–C6 del arquitecto) | C1/C2: bloquean solo `NIVEL_FALTANTE`, `NIVEL_DUPLICADO`, `NIVEL_DESCONOCIDO`, `NIVEL_EN_OTRO_ESTANTE`, `ESTANTE_DESCONOCIDO`, `PASILLO_DESCONOCIDO`, `ZONA_DESCONOCIDA`, `FUERA_DE_LIMITES`, `SOLAPE_ESTANTES` y las fallas de esquema; el resto son advertencias, incluida la entrada en el interior. C3: `estructura_hash` incluye las capacidades de los niveles. C4: el nombre correcto es `configuracion_service.obtener_configuracion`. C5: el 403 al publicar usa `"Solo un administrador puede publicar el layout"`. C6: `/layout/versiones` lista la publicada, las archivadas y el borrador. Además, `GET /almacen/layout` se implementa en el PR 13. | RN-09, RN-10, P-17, P-23; acceptance-criteria.md (AC-51, AC-71); api.md; architecture.md (ADR-14); specs/almacen-3d.md. |
| C-01 | Confirmaciones del director (2026-12-14) | Confirmados: cortes ABC de P-16 (A 20 %, B 30 %, C resto); `productos.stock_minimo` como `NUMERIC(14,3)`; ADR-15 (`GET /almacen/layout` → 200 `{publicado: false}` y `GET /almacen/ruta` → 200 `{encontrada: false, motivo: "sin_camino"}`); elementos [DERIVADO] AC-37, AC-41, AC-54, AC-55 y HU-37. | data-model.md, api.md, architecture.md (ADR-15), acceptance-criteria.md, backlog.md. |
