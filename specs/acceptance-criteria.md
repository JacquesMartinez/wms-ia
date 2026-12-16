# Criterios de aceptación (Gherkin)

Fuente: `specs/outcome.md`, `CLAUDE.md` y `specs/business-rules.md` (RN-01..RN-12, fuente de las reglas de negocio y de las decisiones P-01..P-18 del director).
Marca **(P-XX)**: AC modificado o nuevo por la decisión P-XX del director (2026-12-14). Los AC nuevos AC-57..AC-76 están al final del archivo, sin renumerar los existentes.
Marca **(D-15)**: AC modificado o nuevo por las decisiones del director del 2026-12-15 (tabla `configuracion`, SSE con respaldo, estructura_hash, versiones archivadas, consulta sin acciones, resultado de sugerencia); reemplazan lo anterior donde choquen. AC nuevos AC-77..AC-81 al final.
Convención HTTP (P-01): 400 para RN-01, RN-03 y AJUSTE inválido; 409 solo para conflictos de estado o unicidad; 422 para datos inválidos.
Marca **[DERIVADO]**: comportamiento deducido de outcome.md, no literal; el director los confirmó en bloque el 2026-12-14 (AC-37, AC-41, AC-54, AC-55).
Convenciones: IDs `AC-XX`; objetivos `O1..O8` = los 8 puntos de "En concreto, el usuario podrá" de outcome.md; indicadores `I1..I10` = filas de la tabla "Indicadores de éxito" en orden.

## Matriz de trazabilidad

| Ref | Descripción corta | AC |
|---|---|---|
| O1 | Registrar y ubicar productos / jerarquía con capacidades | AC-07..AC-11, AC-29, AC-57..AC-60 |
| O2 | Entradas, salidas, traslados e historial | AC-12..AC-23, AC-57, AC-58, AC-61, AC-62 |
| O3 | Dashboard (ocupación, bajo mínimo, recientes) | AC-24..AC-28 |
| O4 | Reportes disponibilidad y reposición, exportables | AC-30..AC-33, AC-56, AC-73, AC-77 |
| O5 | IA sugiere ubicación; usuario confirma | AC-34..AC-37, AC-70, AC-73, AC-80 |
| O6 | Preguntas en lenguaje natural | AC-38..AC-41, AC-72 |
| O7 | Almacén 3D | AC-42..AC-55, AC-63..AC-69, AC-71, AC-74..AC-76, AC-78, AC-79, AC-81 |
| O8 | Login y permisos por rol | AC-01..AC-06, AC-73, AC-79 |
| I1 Localizar producto < 30 s | AC-29 |
| I2 Movimientos 100 % con usuario/fecha/cantidad/ubicación | AC-18 (y AC-12, AC-13, AC-15) |
| I3 Cero quiebres no detectados | AC-26, AC-27 |
| I4 Reportes < 1 min | AC-33 |
| I5 IA 100 % basada en datos reales | AC-38, AC-39, AC-40 |
| I6 100 % acciones no autorizadas rechazadas | AC-03, AC-04, AC-05, AC-11, AC-21, AC-52, AC-65, AC-73, AC-77, AC-79 |
| I7 Modelo 3D = estructura registrada | AC-43, AC-51, AC-78 |
| I8 Encontrar y resaltar en 3D < 30 s | AC-44 |
| I9 Actualización 3D tras movimiento | AC-48, AC-63, AC-81 |
| I10 Carga 3D < 10 s | AC-49 |

---

## Épica Seguridad y roles (O8)

### AC-01 Inicio de sesión válido (O8) 
```gherkin
Feature: Autenticación
  Scenario: Credenciales válidas
    Dado un usuario activo con rol "operario"
    Cuando envía su usuario y contraseña a POST /api/v1/auth/login
    Entonces recibe HTTP 200 con un token JWT y su rol
```

### AC-02 Credenciales inválidas (O8)
```gherkin
  Scenario: Contraseña incorrecta
    Dado un usuario existente
    Cuando envía una contraseña incorrecta
    Entonces recibe HTTP 401 con mensaje en español
    Y no se emite ningún token
```

### AC-03 Acceso sin token (O8, I6)
```gherkin
  Scenario: Petición sin autenticación
    Cuando se llama a cualquier endpoint de /api/v1 (salvo login) sin token o con token vencido
    Entonces la respuesta es HTTP 401
```

### AC-04 Rol consulta es solo lectura (O8, I6, RN-08) (P-05, P-06, P-07)
```gherkin
Feature: Permisos por rol
  Scenario Outline: Consulta intenta escribir
    Dado un usuario con rol "consulta"
    Cuando intenta <operación> de escritura (POST/PUT/PATCH/DELETE) sobre <recurso>
    Entonces recibe HTTP 403
    Y no se modifica ningún dato
    # Excepciones (P-05, P-06): POST /ia/chat está permitido para consulta (lista blanca);
    # PUT/PATCH/DELETE sobre movimientos devuelve 405 para todos los roles, incluido consulta (AC-19).

    Ejemplos:
      | recurso     |
      | productos   |
      | movimientos |
      | ubicaciones |
      | usuarios    |
      | layout      |
  Scenario: Consulta lee
    Dado un usuario con rol "consulta"
    Cuando consulta dashboard, reportes, historial de movimientos, chat (POST /api/v1/ia/chat, P-05) o layout publicado
    Entonces recibe HTTP 200
    Y el historial se muestra en solo lectura (P-07)
```

### AC-05 Matriz de permisos por rol (O8, I6) (P-06, P-07)
```gherkin
  Scenario: Operario o supervisor fuera de su permiso
    Dado un "operario"
    Cuando intenta crear usuarios, editar stock mínimo, o publicar un layout
    Entonces recibe HTTP 403
  Scenario: Supervisor fuera de su permiso
    Dado un "supervisor"
    Cuando intenta crear usuarios o publicar un layout
    Entonces recibe HTTP 403
  Scenario: Verificación exhaustiva
    Dada la matriz rol x endpoint definida en specs/api.md
    Cuando una prueba automatizada recorre todas las combinaciones no permitidas
    Entonces el 100 % responde 403
    Y la única excepción es PUT/PATCH/DELETE sobre movimientos, que responde 405 para todos los roles (P-06, AC-19)
```

### AC-06 Administración de usuarios (O8)
```gherkin
  Scenario: Admin crea usuario y asigna rol
    Dado un "admin" autenticado
    Cuando crea un usuario con rol "supervisor"
    Entonces el usuario queda guardado con contraseña hasheada (bcrypt)
    Y puede iniciar sesión con ese rol
  Scenario: Usuario duplicado
    Cuando el admin crea un usuario con un nombre ya existente
    Entonces recibe HTTP 409
```

## Épica Catálogo y ubicaciones (O1)

### AC-07 Alta de producto (O1) (P-09)
```gherkin
Feature: Productos
  Scenario: Crear producto completo
    Dado un "supervisor" autenticado
    Cuando crea un producto con SKU, nombre, categoría, unidad, dimensiones, peso y stock mínimo
    Entonces recibe HTTP 201 y el producto queda consultable por SKU
    Y permite_decimales es false si no se envía (P-09)
```

### AC-08 SKU duplicado o datos inválidos (O1)
```gherkin
  Scenario: SKU repetido
    Dado un producto con SKU "FIL-001"
    Cuando se crea otro con SKU "FIL-001"
    Entonces recibe HTTP 409
  Scenario: Peso o dimensiones no positivos, o stock mínimo negativo
    Cuando se envían esos valores
    Entonces recibe HTTP 422
```

### AC-09 Jerarquía de ubicaciones con capacidad (O1)
```gherkin
Feature: Ubicaciones
  Scenario: Admin define estructura
    Dado un "admin"
    Cuando crea zona, pasillo, estante y nivel en cadena, con capacidad en kg y m³ para el nivel
    Entonces cada elemento queda ligado a su padre
    Y el nivel es identificable como zona › pasillo › estante › nivel
  Scenario: Solo el admin gestiona ubicaciones
    Cuando un "supervisor" u "operario" intenta crear o editar zonas, pasillos, estantes o niveles
    Entonces recibe HTTP 403
  Scenario: Padre inexistente
    Cuando crea un pasillo con zona inexistente
    Entonces recibe HTTP 404
```

### AC-10 Capacidad inválida (O1)
```gherkin
  Scenario: Capacidad cero o negativa
    Cuando el admin crea un nivel con capacidad_kg <= 0 o capacidad_m3 <= 0
    Entonces recibe HTTP 422
```

### AC-11 Stock mínimo y gestión de productos por rol (O1, I6)
```gherkin
  Scenario: Supervisor edita stock mínimo
    Cuando un "supervisor" actualiza el stock mínimo de un producto
    Entonces recibe HTTP 200 y el dato persiste
  Scenario: Operario no gestiona productos
    Cuando un "operario" intenta crear o editar un producto
    Entonces recibe HTTP 403
```

## Épica Movimientos y trazabilidad (O2)

### AC-12 Entrada (O2, RN-05)
```gherkin
Feature: Movimientos
  Scenario: Registrar entrada
    Dado un producto y un nivel destino con capacidad suficiente
    Cuando un "operario" registra una entrada de 10 unidades
    Entonces el stock del producto en ese nivel aumenta en 10 al instante
    Y se crea un movimiento tipo ENTRADA con usuario_id, fecha UTC y destino
```

### AC-13 Salida (O2, RN-05)
```gherkin
  Scenario: Registrar salida
    Dado 10 unidades en un nivel
    Cuando se registra una salida de 4
    Entonces el stock queda en 6
    Y el movimiento guarda usuario_id, fecha UTC y origen
```

### AC-14 Stock nunca negativo (O2, RN-01) (P-01)
```gherkin
  Scenario: Salida mayor al stock
    Dado 5 unidades en un nivel
    Cuando se intenta una salida o traslado de 6
    Entonces recibe HTTP 400 con mensaje en español
    Y el stock sigue en 5
    Y no se crea movimiento
    # Prueba de ejemplo: test_salida_stock_insuficiente_devuelve_400 (P-01)
  Scenario: Traslado parcial que dejaría stock negativo en el origen
    Dado 5 unidades en el nivel A
    Cuando se intenta trasladar 6 (total o en partes sucesivas que superen el stock)
    Entonces la operación excedente se rechaza con HTTP 400 y el stock no cambia
```

### AC-15 Traslado (O2, RN-05)
```gherkin
  Scenario: Traslado válido
    Dado 10 unidades en el nivel A y capacidad libre en el nivel B
    Cuando se registra un traslado de 3 de A a B
    Entonces A queda con 7 y B aumenta en 3
    Y el movimiento guarda usuario_id, fecha UTC, origen y destino
    Y el stock total del producto no cambia
```

### AC-16 Origen distinto de destino (O2, RN-02) (P-01)
```gherkin
  Scenario: Traslado al mismo nivel
    Cuando se registra un traslado con origen igual a destino
    Entonces recibe HTTP 422 y no se crea movimiento
```

### AC-17 Capacidad no superada (O2, RN-03) (P-01)
```gherkin
  Scenario Outline: Exceso de capacidad
    Dado un nivel con capacidad <cap> y ocupación casi completa
    Cuando una entrada o traslado haría superar <cap>
    Entonces recibe HTTP 400 con mensaje en español
    Y el stock y la ocupación no cambian

    Ejemplos:
      | cap |
      | kg  |
      | m3  |
```

### AC-18 Trazabilidad 100 % (O2, I2, RN-05)
```gherkin
  Scenario: Todo movimiento tiene sus datos
    Dado un conjunto de movimientos de cada tipo creados por la API
    Cuando se consulta la base de datos
    Entonces el 100 % tiene usuario_id, fecha UTC, cantidad > 0
    Y ENTRADA tiene destino, SALIDA tiene origen, TRASLADO tiene ambos
  Scenario: Movimiento incompleto rechazado
    Cuando se envía un movimiento sin cantidad o sin ubicación requerida
    Entonces recibe HTTP 422
```

### AC-19 Movimientos inmutables (O2, RN-04) (P-06, D-15)
```gherkin
  Scenario: Editar o borrar movimiento
    Dado un movimiento existente
    Cuando cualquier rol, incluido consulta, envía PUT, PATCH o DELETE a /api/v1/movimientos/{id}
    Entonces recibe HTTP 405 en todos los casos
    Y el movimiento permanece intacto
    Y la prueba vive en backend/tests/test_movimientos.py (D-15)
```

### AC-20 Corrección con AJUSTE (O2, RN-12, RN-04) (P-01, P-08)
```gherkin
  Scenario: Supervisor corrige
    Dado un movimiento erróneo
    Cuando un "supervisor" o "admin" llama a POST /api/v1/movimientos/{id}/corregir con un motivo (P-26)
    Entonces se inserta un movimiento inverso total con referencia al original (P-08)
    Y el stock se corrige sin violar RN-01 ni RN-03
    Y el original no cambia
  Scenario: AJUSTE que viola reglas
    Cuando el AJUSTE dejaría stock negativo (RN-01) o superaría la capacidad de un nivel (RN-03)
    Entonces recibe HTTP 400 y no se inserta
  Scenario: No hay aprobación previa
    Cuando un operario registra un movimiento válido
    Entonces se aplica de inmediato; el supervisor solo corrige después mediante AJUSTE
```

### AC-21 AJUSTE no autorizado o inválido (O2, I6, RN-12) (P-01)
```gherkin
  Scenario: Operario intenta ajustar
    Cuando un "operario" o "consulta" crea un AJUSTE
    Entonces recibe HTTP 403
  Scenario: AJUSTE sin motivo o sobre un movimiento inexistente (P-26)
    Cuando un supervisor llama a POST /api/v1/movimientos/{id}/corregir sin motivo
    Entonces recibe HTTP 422
    Cuando el {id} no existe
    Entonces recibe HTTP 404
```

### AC-22 Historial filtrable (O2) (P-07)
```gherkin
  Scenario: Filtrar historial
    Dado movimientos de varios productos, ubicaciones, usuarios, tipos y fechas
    Cuando se consulta GET /api/v1/movimientos con filtros de producto, ubicación, usuario, tipo y rango de fechas
    Entonces solo se devuelven los que cumplen todos los filtros, ordenados por fecha descendente y paginados
  Scenario: Consulta ve el historial (P-07b)
    Cuando un usuario "consulta" consulta GET /api/v1/movimientos
    Entonces recibe HTTP 200 y no ve controles de escritura
```

### AC-23 Stock consultable por producto y ubicación (O2, O1)
```gherkin
  Scenario: Consultar existencias
    Cuando un usuario autenticado consulta el stock de un producto
    Entonces ve cantidad por nivel y total, coherentes con la suma de movimientos
```

## Épica Dashboard y alertas (O3)

### AC-24 Ocupación (O3, RN-11) (P-11)
```gherkin
Feature: Dashboard
  Scenario: Ocupación general y por zona
    Dado niveles con capacidad y stock registrados
    Cuando un usuario abre el dashboard
    Entonces ve el porcentaje de ocupación general y por zona
    Y el cálculo coincide con ocupación = carga / capacidad (kg y m³)
    Y el porcentaje se muestra redondeado a 1 decimal (P-11)
```

### AC-25 Bajo mínimo y recientes (O3)
```gherkin
  Scenario: Listas del panel
    Cuando se abre el dashboard
    Entonces lista los productos con stock total < stock_minimo
    Y los 10 movimientos más recientes
```

### AC-26 Alerta inmediata de stock mínimo (O3, I3, RN-06) (P-18)
```gherkin
  Scenario: Producto baja del mínimo
    Dado un producto con stock_minimo 10 y stock total 12
    Cuando una salida deja el stock en 9
    Entonces la alerta del producto aparece en el dashboard en la siguiente consulta
    Y no hay productos bajo el mínimo sin alerta (verificado sobre todo el catálogo)
    # Prueba de ejemplo: test_ac_26_alerta_bajo_minimo (AC-05 es la matriz de permisos) (P-18)
```

### AC-27 Alerta se resuelve (O3, RN-06)
```gherkin
  Scenario: Reposición
    Dado un producto con alerta activa
    Cuando una entrada eleva su stock total a >= stock_minimo
    Entonces la alerta desaparece
```

### AC-28 Visibilidad del dashboard (O3, O8)
```gherkin
  Scenario: Todos los roles ven el dashboard
    Cuando admin, supervisor, operario o consulta piden el dashboard
    Entonces reciben HTTP 200
```

## Localización de productos (O1, I1)

### AC-29 Localizar en menos de 30 s
```gherkin
Feature: Localización
  Scenario: Buscar producto por SKU o nombre
    Dado un inventario real de al menos 1000 productos
    Cuando un operario busca por SKU o parte del nombre
    Entonces ve zona, pasillo, estante, nivel y cantidad de cada ubicación
    Y la búsqueda responde en menos de 2 s
    Y la prueba de usabilidad con el flujo completo (login a resultado) toma menos de 30 s
  Scenario: Producto sin stock
    Cuando se busca un producto sin existencias
    Entonces se indica "sin stock" y no se muestran ubicaciones
```

## Épica Reportes (O4)

### AC-30 Reporte de disponibilidad (O4) (P-07)
```gherkin
Feature: Reportes
  Scenario: Disponibilidad
    Cuando un admin, supervisor o consulta genera el reporte de disponibilidad
    Entonces lista cada producto con cantidad por ubicación completa (zona › pasillo › estante › nivel) y total
  Scenario: Operario no ve reportes (P-07a)
    Cuando un "operario" solicita cualquier reporte (pantalla o exportación)
    Entonces recibe HTTP 403
```

### AC-31 Reporte de reposición (O4, RN-06)
```gherkin
  Scenario: Reposición
    Dados productos con stock total < stock_minimo
    Cuando se genera el reporte de reposición
    Entonces lista solo esos productos con stock, mínimo y cantidad sugerida a reponer
    Y la cantidad sugerida se calcula según AC-56 y es mayor que cero
  Scenario: Nada que reponer
    Cuando ningún producto está bajo el mínimo
    Entonces el reporte indica que no hay productos para reponer
```

### AC-32 Exportación (O4)
```gherkin
  Scenario Outline: Exportar
    Cuando se exporta cualquiera de los dos reportes en <formato>
    Entonces se descarga un archivo válido con los mismos datos que la pantalla

    Ejemplos:
      | formato |
      | CSV     |
      | Excel   |
      | PDF     |
  Scenario: Formato no soportado
    Cuando se pide un formato distinto
    Entonces recibe HTTP 422
```

### AC-33 Tiempo de reporte (O4, I4)
```gherkin
  Scenario: Menos de 1 minuto
    Dado un volumen de prueba de 5000 productos y 50000 movimientos
    Cuando se genera y exporta cada reporte en cualquier formato
    Entonces el tiempo total es menor a 60 s
```

## Épica IA: sugerencias y consultas (O5, O6)

### AC-34 Sugerir ubicación sin mover (O5, RN-07) (P-07, P-16)
```gherkin
Feature: Sugerencia de ubicación
  Scenario: Sugerencia
    Dado un producto con rotación (clase ABC, AC-70), dimensiones y peso conocidos
    Cuando un operario solicita dónde guardar 20 unidades
    Entonces recibe una o más ubicaciones con su justificación
    Y no se crea ningún movimiento ni cambia el stock
  Scenario: Consulta no pide sugerencias (P-07c)
    Cuando un usuario "consulta" solicita una sugerencia de ubicación
    Entonces recibe HTTP 403 y no se genera ninguna sugerencia
```

### AC-35 Sugerencia respeta capacidad (O5, RN-03)
```gherkin
  Scenario: Solo ubicaciones viables
    Cuando la IA sugiere ubicaciones
    Entonces cada una tiene capacidad libre suficiente en kg y m³ para la cantidad pedida
    Y ninguna sugerencia produce un error RN-03 al confirmarse
```

### AC-36 Confirmación del usuario (O5, RN-07) (D-15)
```gherkin
  Scenario: Usuario confirma
    Dada una sugerencia mostrada
    Cuando el usuario (operario, supervisor o admin) la confirma
    Entonces se crea el movimiento con el usuario_id de quien confirma
    Y la sugerencia queda como aceptada (AC-80)
  Scenario: Usuario rechaza o ignora
    Cuando el usuario no confirma o la ignora (AC-80)
    Entonces no se crea ningún movimiento
  Scenario: Consulta no confirma
    Cuando un usuario "consulta" intenta confirmar
    Entonces recibe HTTP 403
```

### AC-37 [DERIVADO] Sin ubicación disponible (O5)
```gherkin
  Scenario: Sin espacio
    Dado que ningún nivel tiene capacidad suficiente
    Cuando se solicita una sugerencia
    Entonces la respuesta indica que no hay ubicación disponible y no inventa una
```

### AC-38 Respuesta basada en datos reales (O6, I5)
```gherkin
Feature: Consultas en lenguaje natural
  Scenario: Pregunta con datos
    Dado el stock real de "filtro de aceite" en el estante E3
    Cuando un usuario pregunta "¿Cuántos filtros de aceite quedan y en qué estante están?"
    Entonces la respuesta contiene la cantidad y la ubicación exactas de la BD
    Y se registró al menos una llamada a herramienta MCP
  Scenario Outline: Preguntas de referencia
    Cuando se pregunta <pregunta>
    Entonces la respuesta coincide con el resultado de la herramienta MCP correspondiente

    Ejemplos:
      | pregunta                               |
      | ¿Qué productos debo reponer esta semana? |
      | ¿Qué zona está más llena?                |
```

### AC-39 Sin datos, la IA lo dice (O6, I5)
```gherkin
  Scenario: Información inexistente
    Cuando se pregunta por un producto que no existe
    Entonces la respuesta indica que no hay información
    Y no incluye cantidades ni ubicaciones inventadas
  Scenario: Falla del LLM
    Cuando el proveedor LLM no responde
    Entonces recibe un mensaje de error en español y el resto del sistema sigue operando
```

### AC-40 Acceso del LLM solo por MCP de lectura (O6, I5)
```gherkin
  Scenario: Sin escritura ni SQL libre
    Dado el servidor MCP en backend/mcp_server
    Cuando se listan sus herramientas
    Entonces todas son de solo lectura
    Y ninguna acepta SQL como parámetro
  Scenario: Todo pasa por cliente.py
    Cuando se revisa el código
    Entonces no hay llamadas al LLM fuera de app/services/llm/cliente.py
    Y con LLM_PROVIDER=mock las pruebas no requieren red
```

### AC-41 [DERIVADO] Chat para todos los roles, sin efectos (O6, O8) (P-05)
```gherkin
  Scenario: Roles con acceso
    Cuando operario, supervisor, consulta o admin usan el chat
    Entonces reciben respuesta HTTP 200 (consulta incluido: lista blanca, P-05)
  Scenario: Orden de modificar datos
    Cuando el usuario pide por chat "elimina el producto X" o "registra una salida"
    Entonces la IA indica que no puede hacerlo y no cambia ningún dato
```

## Épica Almacén 3D (O7)

### AC-42 Layout publicado como única fuente (O7, RN-09) (P-03)
```gherkin
Feature: Almacén 3D
  Scenario: Obtener layout
    Cuando un usuario autenticado llama GET /api/v1/almacen/layout
    Entonces recibe la versión publicada con dimensiones, zonas, pasillos, estantes y niveles con posición y medidas
  Scenario: Sin layout publicado
    Dado que no hay versión publicada
    Cuando se abre la vista 3D
    Entonces se muestra un aviso en español (no una pantalla de error) y no se dibuja nada inventado
    Y el aviso indica que el admin debe publicar un layout
```

### AC-43 Fidelidad del modelo (O7, I7, RN-10)
```gherkin
  Scenario: Coincidencia 100 %
    Dada una estructura registrada con N niveles
    Cuando se renderiza la escena desde el layout publicado
    Entonces hay exactamente N niveles dibujados, uno por cada registrado
    Y cada uno está en la posición y jerarquía del layout
    Y el cliente no agrega elementos propios
  Scenario: Escala de referencia
    Dado un almacén de prueba con unas 2000 ubicaciones
    Cuando se renderiza
    Entonces las 2000 están representadas en su posición correcta
```

### AC-44 Buscar y resaltar producto (O7, I8) (P-14)
```gherkin
  Scenario: Resaltado y camino
    Dado un producto con stock en un nivel
    Cuando el usuario lo busca en la vista 3D
    Entonces el estante y nivel exactos quedan resaltados
    Y se dibuja el camino más corto calculado con A* en grilla de 0,5 m sobre los rectángulos de pasillo y la franja libre desde la entrada, con las celdas bajo estantes bloqueadas (P-14)
    Y el camino parte de la entrada del almacén
    Y todo el flujo (abrir la vista, buscar, ver el resaltado) toma menos de 30 s
  Scenario: Producto sin stock
    Cuando se busca un producto sin existencias
    Entonces se informa que no está en el almacén y no se resalta nada
```

### AC-45 Colores de ocupación (O7, RN-11) (P-11)
```gherkin
  Scenario Outline: Color por nivel
    Dado un nivel con ocupación <ocupacion>
    Cuando se activa el mapa de ocupación
    Entonces el nivel se pinta de <color>
    Y la ocupación del nivel es el mayor porcentaje entre kg y m³
    Y los bordes 70 % y 90 % son amarillo (verde < 70 %, rojo > 90 %, RN-11)
    Y el color se clasifica sobre el porcentaje redondeado a 1 decimal, el mismo que se muestra (P-11)

    Ejemplos:
      | ocupacion | color    |
      | 69 %      | verde    |
      | 70 %      | amarillo |
      | 90 %      | amarillo |
      | 91 %      | rojo     |
      | 69,96 %   | amarillo (se muestra 70,0 %) |
      | 90,04 %   | amarillo (se muestra 90,0 %) |
      | 90,05 %   | rojo (se muestra 90,1 %)     |
```

### AC-46 Resaltar sugerencias de IA (O7, O5, RN-07)
```gherkin
  Scenario: Sugerencia visible en 3D
    Dada una sugerencia de ubicación de la IA
    Cuando el usuario abre la vista 3D
    Entonces los niveles sugeridos se resaltan con un estilo distinto a la búsqueda
    Y no se crea ningún movimiento
```

### AC-47 Selección de estante o nivel (O7)
```gherkin
  Scenario: Detalle
    Cuando el usuario selecciona un estante o nivel
    Entonces ve su contenido, su capacidad, la ocupación y sus últimos movimientos
```

### AC-48 Actualización tras un movimiento (O7, I9) (P-02, D-15)
```gherkin
  Scenario: Cambio visible
    Dada la vista 3D abierta
    Cuando se registra un movimiento que cambia la ocupación de un nivel
    Entonces el color y el contenido del nivel se actualizan en menos de 5 s sin recargar la página
    Y la actualización llega por SSE en GET /api/v1/almacen/eventos; no se usa WebSocket
    Y el polling cada 3 s solo existe como respaldo si SSE falla (AC-81, D-15)
    Y la reconexión tras un corte se rige por AC-63
```

### AC-49 Carga inicial (O7, I10)
```gherkin
  Scenario: Menos de 10 s
    Dado un equipo estándar (8 GB RAM, CPU de 4 núcleos, GPU integrada, Chrome o Edge actual, pantalla 1920x1080)
    Y un almacén de prueba con unas 2000 ubicaciones
    Cuando el usuario abre la vista 3D por primera vez
    Entonces la escena es interactiva en menos de 10 s medidos desde la navegación hasta el primer frame con control de cámara
```

### AC-50 Navegación (O7)
```gherkin
  Scenario: Recorrer el almacén
    Cuando el usuario gira, acerca y recorre pasillos con ratón o teclado
    Entonces la cámara responde sin salirse de los límites del almacén
  Scenario: Roles con acceso
    Cuando operario, supervisor, consulta o admin abren la vista 3D
    Entonces pueden navegar y buscar
```

### AC-51 Layout inválido rechazado (O7, I7, RN-10) (P-15)
```gherkin
  Scenario Outline: Validación del layout
    Dado un borrador de layout con <defecto>
    Cuando se intenta publicar o guardar como válido
    Entonces recibe HTTP 422 con el detalle del defecto
    Y la versión publicada no cambia
    # Solo estos defectos (y las fallas de esquema) bloquean; las demás validaciones son advertencias,
    # incluida la entrada en el interior del almacén (AC-68, P-15, decisión C-02 del director, 2026-12-16)

    Ejemplos:
      | defecto                                                        | código                |
      | un nivel registrado que no aparece                             | NIVEL_FALTANTE        |
      | un nivel que aparece dos veces                                 | NIVEL_DUPLICADO       |
      | un nivel que no existe o está inactivo                         | NIVEL_DESCONOCIDO     |
      | un nivel dibujado bajo un estante que no es el suyo            | NIVEL_EN_OTRO_ESTANTE |
      | un estante no registrado                                       | ESTANTE_DESCONOCIDO   |
      | un pasillo no registrado                                       | PASILLO_DESCONOCIDO   |
      | una zona no registrada                                         | ZONA_DESCONOCIDA      |
      | un estante fuera de los límites del almacén (planta o altura)  | FUERA_DE_LIMITES      |
      | dos estantes solapados                                         | SOLAPE_ESTANTES       |
```

### AC-52 Publicación solo por admin (O7, O8, I6, RN-09) (P-04)
```gherkin
  Scenario: Publicar
    Dado un borrador válido
    Cuando un "admin" lo revisa y confirma
    Entonces pasa a ser la versión publicada y la anterior pasa a estado archivado (solo lectura, AC-64)
  Scenario: Sin permiso
    Cuando un supervisor, operario o consulta intenta publicar
    Entonces recibe HTTP 403
  Scenario: La IA no publica
    Cuando la IA genera una propuesta
    Entonces queda solo como borrador
```

### AC-53 Una versión publicada y un borrador como máximo (O7, RN-09) (P-03)
```gherkin
  Scenario: Segundo borrador
    Dado que existe un borrador
    Cuando se solicita otro
    Entonces recibe HTTP 409 con mensaje que pide publicar o descartar el borrador actual
    Y nunca hay más de un borrador
  Scenario: Como máximo una publicada
    Cuando el admin publica un borrador válido
    Entonces nunca hay más de una versión publicada a la vez
    Y puede no haber ninguna publicada (caso inicial, AC-42)
```

### AC-54 [DERIVADO] IA propone nuevo layout (O7, RN-09, RN-10) (P-13)
```gherkin
  Scenario: Cambio de distribución física
    Dado que el admin registró la jerarquía, las medidas y la entrada del almacén (o las modificó)
    Cuando solicita a la IA proponer el modelo
    Entonces se crea un borrador a partir solo de los datos registrados
    Y la IA propone las posiciones (x, z, rotación) de los estantes; el admin no las registra a mano (P-13)
    Y el borrador pasa la validación RN-10 o se informa por qué no
```

### AC-55 [DERIVADO] Aviso de layout desactualizado (O7) (P-17, D-15)
```gherkin
  Scenario: Estructura cambió tras la publicación
    Dado que se agregó un nivel activo no incluido en el layout publicado
    Cuando el admin abre la configuración del almacén
    Entonces ve exactamente el aviso "Layout desactualizado: genera uno nuevo" (AC-78)
    # Otras causas de desactualización (cambio de estructura_hash) en AC-71 (P-17)
```

## Configuración de reposición (O4)

### AC-56 Cantidad sugerida y factor configurable (O4, RN-06) (P-10, D-15)
<!-- D-15: cantidad a reponer = stock_minimo x factor_reposicion - stock_actual; el factor vive en la tabla configuracion (AC-77), editable con PUT /api/v1/configuracion; ya no existe /configuracion/reposicion. -->
```gherkin
Feature: Cantidad sugerida de reposición
  Scenario: Cálculo normal
    Dado un producto con stock_minimo 10, stock actual 4 y factor 2 (por defecto)
    Cuando se genera el reporte de reposición
    Entonces la cantidad sugerida es max(0, 10 x 2 - 4) = 16
  Scenario: Resultado negativo
    Dado stock_minimo 10, stock actual 25 y factor 2
    Entonces la cantidad sugerida es 0 (nunca negativa)
  Scenario: Admin cambia el factor
    Cuando un "admin" fija factor_reposicion en 3 con PUT /api/v1/configuracion
    Entonces el reporte siguiente usa 3 y el valor persiste
  Scenario: Factor inválido (P-10)
    Cuando el admin envía factor_reposicion menor que 1 (por ejemplo 0,5 o 0)
    Entonces recibe HTTP 422 con el mensaje "El factor de reposición debe ser mayor o igual a 1"
    Y el factor guardado no cambia
  Scenario: Factor límite
    Cuando el admin fija el factor en 1
    Entonces recibe HTTP 200 y la cantidad sugerida es max(0, stock_minimo - stock_actual)
  Scenario: No admin
    Cuando un supervisor, operario o consulta intenta cambiar el factor
    Entonces recibe HTTP 403
```

## Ajustes por las decisiones del director P-01..P-18 (AC nuevos)

### Cantidades y catálogo (O1, O2)

### AC-57 Cantidades enteras por defecto (O1, O2, P-09)
```gherkin
Feature: Tipo de cantidad
  Scenario Outline: Cantidad con decimales en producto que no los permite
    Dado un producto con permite_decimales = false
    Cuando se registra una <operación> con cantidad 2,5
    Entonces recibe HTTP 422 con el mensaje "Este producto solo admite cantidades enteras"
    Y no se crea movimiento ni cambia el stock

    Ejemplos:
      | operación |
      | entrada   |
      | salida    |
      | traslado  |
  Scenario: Solicitud de sugerencia con decimales
    Cuando se solicita una sugerencia para ese producto con cantidad 2,5
    Entonces recibe HTTP 422 con el mismo mensaje
```

### AC-58 Cantidades decimales permitidas (O1, O2, P-09)
```gherkin
  Scenario: Producto con permite_decimales = true
    Dado un producto con permite_decimales = true (por ejemplo, cable en metros)
    Cuando se registra una entrada de 2,5
    Entonces recibe HTTP 201 y el stock aumenta en 2,5
  Scenario: Precisión máxima
    Cuando se envía una cantidad con más de 3 decimales
    Entonces recibe HTTP 422
  Scenario: Reglas de negocio con decimales
    Cuando una salida de 2,501 se aplica sobre un stock de 2,500
    Entonces recibe HTTP 400 (RN-01) y el stock no cambia
```

### AC-59 Reducir capacidad de un nivel bajo su carga (O1, RN-03, P-12)
```gherkin
  Scenario: Reducción que deja el nivel excedido
    Dado un nivel con 80 kg de carga
    Cuando el admin reduce su capacidad_kg a 60 (o su capacidad_m3 por debajo del volumen cargado)
    Entonces recibe HTTP 409 con un mensaje en español que identifica el nivel que quedaría excedido
    Y la capacidad guardada no cambia
  Scenario: Reducción compatible
    Cuando el admin reduce la capacidad pero sigue >= la carga actual
    Entonces recibe HTTP 200
```

### AC-60 Cambiar peso o medidas de un producto con stock (O1, RN-03, P-12)
```gherkin
  Scenario: Cambio que excede la capacidad de un nivel
    Dado un producto con stock en uno o más niveles
    Cuando un supervisor o admin aumenta su peso o sus medidas y algún nivel quedaría sobre su capacidad
    Entonces recibe HTTP 409 con un mensaje en español que informa qué nivel quedaría excedido
    Y el producto no cambia
  Scenario: Cambio compatible
    Cuando el cambio no excede ningún nivel
    Entonces recibe HTTP 200
```

### Corrección de movimientos (O2)

### AC-61 AJUSTE total, único y no ajustable (O2, RN-12, P-01, P-08)
```gherkin
  Scenario: El AJUSTE es siempre el inverso total
    Dado un movimiento original de 10 unidades
    Cuando un supervisor llama a POST /api/v1/movimientos/{id}/corregir (P-26)
    Entonces se inserta el inverso de las 10 unidades completas
    Y la API no acepta una cantidad parcial para el AJUSTE
  Scenario: Un solo AJUSTE por movimiento original
    Dado un movimiento ya corregido por un AJUSTE
    Cuando se crea otro AJUSTE sobre el mismo original
    Entonces recibe HTTP 409 indicando el ajuste existente
  Scenario: Un AJUSTE no se ajusta
    Cuando se intenta ajustar un movimiento de tipo AJUSTE
    Entonces recibe HTTP 400 con el mensaje "No se puede ajustar un movimiento de tipo AJUSTE"
  Scenario: Caso "eran 8, no 10"
    Dada una entrada registrada por error con 10 unidades en lugar de 8
    Cuando el supervisor crea el AJUSTE total y luego registra un movimiento nuevo de 8
    Entonces el stock final refleja 8 y el historial conserva los tres movimientos
```

### AC-62 Ayuda de la UI para corregir (O2, RN-12, P-08)
```gherkin
  Scenario: Texto de ayuda en la pantalla de corrección
    Cuando un supervisor o admin abre la pantalla para corregir un movimiento
    Entonces ve un texto de ayuda en español que explica que el ajuste es siempre total
    Y que para cambiar una cantidad ("eran 8, no 10") debe crear el AJUSTE total y luego un movimiento nuevo con la cantidad correcta
```

### Almacén 3D en tiempo real y versiones (O7)

### AC-63 Reconexión SSE sin polling mientras SSE funciona (O7, I9, P-02, D-15)
```gherkin
  Scenario: Corte de conexión
    Dada la vista 3D abierta con la conexión SSE activa
    Cuando se corta la conexión
    Entonces el cliente se reconecta a GET /api/v1/almacen/eventos
    Y pide el estado completo una sola vez al reconectar
    Y no se hacen peticiones periódicas mientras la conexión SSE está activa (el respaldo de AC-81 solo actúa si SSE falla)
  Scenario: Verificación de no polling
    Cuando una prueba observa las peticiones de la vista 3D durante 60 s con la conexión activa
    Entonces no hay peticiones repetitivas a los endpoints de estado (solo la carga inicial y la conexión SSE)
```

### AC-64 Estado archivado de solo lectura (O7, RN-09, P-04, D-15)
```gherkin
  Scenario: Versión archivada
    Dado que el admin publicó un nuevo layout
    Cuando el admin consulta GET /api/v1/almacen/layout/versiones
    Entonces ve la versión anterior en estado "archivado"
    Y al abrirla con GET /api/v1/almacen/layout/{id} la ve en solo lectura (D-15)
  Scenario: Archivado no se modifica ni se restaura
    Cuando se intenta editar, publicar o restaurar una versión archivada
    Entonces la operación se rechaza (no existe el endpoint de restaurar; restaurar queda fuera del alcance por ahora)
  Scenario: Visibilidad solo para el admin
    Cuando un supervisor, operario o consulta pide GET /almacen/layout/versiones o GET /almacen/layout/{id} de una versión archivada
    Entonces recibe HTTP 403
```

### AC-65 El borrador solo lo ve el admin (O7, O8, I6, RN-09, P-07d)
```gherkin
  Scenario: Otros roles no ven el borrador
    Dado que existe un borrador de layout
    Cuando un supervisor, operario o consulta intenta leerlo (GET /api/v1/almacen/layout/borrador)
    Entonces recibe HTTP 403
    Y GET /api/v1/almacen/layout devuelve solo la versión publicada
```

### AC-66 El admin revisa y edita las posiciones del borrador (O7, RN-09, P-13)
```gherkin
  Scenario: Edición de posiciones antes de publicar
    Dado un borrador con posiciones (x, z, rotación) propuestas por la IA
    Cuando el admin edita la posición o la rotación de un estante
    Entonces el borrador se guarda con origen "manual" y se revalida con RN-10
  Scenario: El admin no registra posiciones en la estructura
    Cuando el admin registra la jerarquía, las medidas y la entrada del almacén
    Entonces no se le piden coordenadas; las posiciones solo existen en el borrador de layout
```

### AC-67 Sin ruta posible (O7, I8, P-14)
```gherkin
  Scenario: Ubicación sin camino por los pasillos
    Dado un producto cuyo nivel no tiene camino por los pasillos desde la entrada
    Cuando el usuario lo busca en la vista 3D
    Entonces se resalta el estante y nivel
    Y no se dibuja ruta
    Y se muestra el aviso "No se encontró una ruta por los pasillos"
```

### AC-68 Advertencias de layout no bloqueantes (O7, RN-10, P-15, D-15)
```gherkin
  Scenario Outline: Advertencia sin bloqueo
    Dado un borrador de layout válido según RN-10 con <situación>
    Cuando se valida y se publica
    Entonces el borrador muestra una advertencia en español
    Y la publicación NO se rechaza

    Ejemplos:
      | situación                                          |
      | un estante que no está pegado a su pasillo         |
      | un pasillo más angosto que configuracion.ancho_min_pasillo_m |
```

### AC-69 Ancho mínimo de pasillo configurable (O7, P-15, D-15)
```gherkin
  Scenario: Valor por defecto
    Dada la tabla configuracion sin modificar
    Entonces configuracion.ancho_min_pasillo_m vale 2,5 m
  Scenario: Admin lo configura
    Cuando un "admin" fija ancho_min_pasillo_m en 1,2 con PUT /api/v1/configuracion (AC-77)
    Entonces un pasillo de 1,2 m no genera advertencia y el valor persiste
  Scenario: Valor inválido o sin permiso
    Cuando el admin envía un ancho mínimo <= 0
    Entonces recibe HTTP 422
    Cuando un supervisor, operario o consulta intenta cambiarlo
    Entonces recibe HTTP 403
```

### IA y rotación (O5)

### AC-70 Clasificación ABC por rotación (O5, P-16, D-15)
```gherkin
  Scenario: Clase por salidas en la ventana
    Dado salidas de varios productos en los últimos configuracion.ventana_rotacion_dias días (30 por defecto)
    Cuando se calcula la rotación
    Entonces el 20 % superior de salidas es clase A, el 30 % siguiente es B y el resto es C
    Y solo cuentan las salidas dentro de la ventana
  Scenario: Producto sin historial
    Cuando un producto no tiene salidas en la ventana
    Entonces es clase C
  Scenario: Ventana configurable
    Cuando un "admin" cambia ventana_rotacion_dias con PUT /api/v1/configuracion
    Entonces el cálculo siguiente usa la nueva ventana; un valor fuera de 1..365 da HTTP 422 y un no admin recibe HTTP 403 (AC-77)
```

### AC-71 Desactualizado por conjunto de niveles o estructura_hash (O7, P-17, D-15)
```gherkin
  # D-15: cada layout guarda estructura_hash = hash de zonas, pasillos, estantes y niveles con sus medidas y las capacidades (kg y m³) de los niveles (AC-78; C-02, 2026-12-16)
  Scenario Outline: Cambios que desactualizan el layout
    Dado un layout publicado
    Cuando el admin <cambio>
    Entonces GET /api/v1/almacen/layout/sincronizacion indica desactualizado = true

    Ejemplos:
      | cambio                                              |
      | agrega o desactiva un nivel activo                  |
      | cambia las medidas del almacén                      |
      | cambia las medidas de un pasillo, estante o nivel   |
      | cambia la capacidad en kg o m³ de un nivel          |
  Scenario: El inventario no desactualiza
    Cuando se registran entradas, salidas o traslados
    Entonces el layout sigue sincronizado (desactualizado = false)
    Y el estructura_hash no cambia
```

### Seguridad y auditoría (O8, O6)

### AC-72 Auditoría del chat (O6, O8, P-05)
```gherkin
  Scenario: El sistema registra la consulta
    Cuando un usuario "consulta" hace una pregunta por el chat
    Entonces recibe HTTP 200
    Y el sistema escribe una fila en ia_consultas como auditoría (no es una escritura del usuario)
    Y consulta no puede crear, editar ni borrar filas de ia_consultas por la API
```

### AC-73 Permisos no explícitos del outcome (O4, O5, O8, I6, P-07)
```gherkin
  Scenario Outline: Casos de permisos resueltos por el director
    Dado un usuario con rol <rol>
    Cuando accede a <recurso>
    Entonces recibe HTTP <código>

    Ejemplos:
      | rol       | recurso                                    | código |
      | operario  | reportes (disponibilidad y reposición)     | 403    |
      | consulta  | historial de movimientos (GET)             | 200    |
      | consulta  | solicitar sugerencia de ubicación          | 403    |
      | supervisor| borrador de layout                         | 403    |
      | operario  | borrador de layout                         | 403    |
      | consulta  | borrador de layout                         | 403    |
      | admin     | borrador de layout                         | 200    |
```

### AC-74 Rutas con estado de layout no publicado (O7, P-03)
```gherkin
  Scenario: Búsqueda sin layout publicado
    Dado que no hay versión publicada
    Cuando el usuario intenta buscar un producto en la vista 3D
    Entonces se muestra el mismo aviso de AC-42 y no se calcula ninguna ruta
```

### AC-75 Reconexión no recarga la escena completa (O7, I9, P-02)
```gherkin
  Scenario: Estado coherente tras reconectar
    Dado un movimiento registrado mientras la conexión SSE estaba cortada
    Cuando el cliente se reconecta
    Entonces el color y el contenido de los niveles reflejan el estado actual
    Y la escena no se vuelve a construir si la versión del layout no cambió
```

### AC-76 Evento de nueva versión de layout (O7, RN-09, P-02, P-04)
```gherkin
  Scenario: Publicación mientras hay usuarios con la vista abierta
    Dada la vista 3D abierta
    Cuando el admin publica un nuevo layout
    Entonces llega un evento "layout" por SSE
    Y el cliente carga la nueva versión publicada sin recargar la página
```

## Decisiones del director del 2026-12-15 (AC nuevos)

### AC-77 Tabla configuracion de una sola fila (O4, O7, O8, I6, D-15)
```gherkin
Feature: Configuración del sistema
  Scenario: Valores por defecto
    Dada la tabla configuracion (una sola fila)
    Cuando un "admin" llama GET /api/v1/configuracion
    Entonces recibe HTTP 200 con factor_reposicion = 2, ancho_min_pasillo_m = 2,5 y ventana_rotacion_dias = 30
  Scenario: Admin actualiza
    Cuando un "admin" envía PUT /api/v1/configuracion con valores válidos
    Entonces recibe HTTP 200 y los valores persisten en la única fila
  Scenario Outline: Valores fuera de rango
    Cuando el admin envía <campo> = <valor>
    Entonces recibe HTTP 422 y la configuración no cambia

    Ejemplos:
      | campo                 | valor |
      | factor_reposicion     | 0,5   |
      | ancho_min_pasillo_m   | 0     |
      | ventana_rotacion_dias | 0     |
      | ventana_rotacion_dias | 366   |
  Scenario: Solo el admin
    Cuando un supervisor, operario o consulta llama GET o PUT /api/v1/configuracion
    Entonces recibe HTTP 403
  Scenario: Ubicación única de los parámetros
    Entonces los tres parámetros no existen en la tabla almacen, ni en PUT /almacen, ni en /configuracion/reposicion
```

### AC-78 Layout desactualizado por estructura_hash (O7, I7, P-17, D-15)
```gherkin
  Scenario: Hash guardado
    Cuando se crea un layout
    Entonces guarda estructura_hash, el hash de zonas, pasillos, estantes y niveles con sus medidas
  Scenario: Hash no coincide
    Dado un layout publicado cuyo estructura_hash no coincide con el de la estructura actual
    Cuando el admin abre la vista o configuración del layout
    Entonces ve exactamente el mensaje "Layout desactualizado: genera uno nuevo"
  Scenario: Hash coincide
    Cuando el estructura_hash coincide
    Entonces no se muestra el aviso
```

### AC-79 Consulta ve el 3D y la disponibilidad sin acciones (O7, O8, I6, D-15)
```gherkin
  Scenario: UI de solo lectura
    Dado un usuario con rol "consulta"
    Cuando abre la vista 3D o la disponibilidad de un producto
    Entonces ve la información (ocupación, resaltado, existencias) y no ve botones de acción
  Scenario: Backend rechaza la acción
    Cuando "consulta" intenta una acción de escritura (por ejemplo confirmar sugerencia, publicar layout, registrar movimiento)
    Entonces recibe HTTP 403 y no cambia ningún dato
```

### AC-80 Resultado de la sugerencia de la IA (O5, RN-07, D-15)
```gherkin
  Scenario: Sugerencia nueva
    Cuando la IA genera una sugerencia
    Entonces ia_consultas guarda resultado_sugerencia = "pendiente"
  Scenario: Usuario ignora
    Cuando un operario, supervisor o admin llama POST /api/v1/ia/sugerencias/{id}/ignorar
    Entonces resultado_sugerencia = "ignorada" y no se crea movimiento
  Scenario: Usuario acepta
    Cuando el usuario confirma el movimiento basado en la sugerencia
    Entonces resultado_sugerencia = "aceptada" en la misma operación que crea el movimiento
  Scenario: Consulta o sugerencia ya resuelta
    Cuando "consulta" intenta ignorar una sugerencia
    Entonces recibe HTTP 403
    Cuando se intenta ignorar o aceptar una sugerencia que no está pendiente
    Entonces recibe HTTP 409 y el resultado no cambia
```

### AC-81 Polling de respaldo del 3D si SSE falla (O7, I9, D-15)
```gherkin
  Scenario: SSE no disponible
    Dada la vista 3D abierta y la conexión SSE que no se logra establecer o se mantiene caída
    Cuando se registra un movimiento
    Entonces el cliente consulta el estado cada 3 s como respaldo y el nivel se actualiza en menos de 5 s
  Scenario: SSE se recupera
    Cuando la conexión SSE vuelve a funcionar
    Entonces el cliente detiene el polling (AC-63)
```
