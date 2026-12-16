# Backlog priorizado

Formato: HU-XX | prioridad MoSCoW | estimación (puntos de historia, Fibonacci, aproximada) | AC que la validan.
Issues de GitHub creados el 2026-12-14 (#5 a #41), uno por historia Must/Should/Could; las Won't (HU-33, HU-34, HU-35, HU-41) no tienen issue.
Se ajustó el 2026-12-14 a las decisiones P-01..P-18 (fuente: `specs/business-rules.md`, sección Decisiones tomadas); lo modificado lleva la marca (P-XX). Ajustado de nuevo el 2026-12-15 a las decisiones D-15 (ver acceptance-criteria.md); HU afectadas: HU-08, HU-12, HU-22, HU-30, HU-36, HU-37, HU-38, HU-39, HU-40.

## Resumen por prioridad

| Prioridad | Historias | Puntos |
|---|---|---|
| Must | 28 | 143 |
| Should | 6 | 19 |
| Could | 3 | 8 |
| Won't (por ahora) | 4 | - |
| **Total** | **41** | 170 |

## Épica E1 Seguridad y usuarios

### Rol Administrador
- **HU-01** (#5) Como administrador, quiero crear usuarios y asignarles un rol, para que cada persona vea y haga solo lo que le corresponde. Must, 5 pts. AC-06, AC-05.
- **HU-02** (#6) Como administrador, quiero definir zonas, pasillos, estantes y niveles con capacidad en kg y m³, para reflejar la estructura real del almacén. Must, 8 pts. AC-09, AC-10, AC-59 (P-12: reducir capacidad bajo la carga da 409).

### Todos los roles
- **HU-03** (#7) Como usuario del almacén, quiero iniciar sesión con mi usuario y contraseña, para acceder de forma segura. Must, 5 pts. AC-01, AC-02, AC-03.
- **HU-04** (#8) Como administrador, quiero que toda acción fuera del rol del usuario sea rechazada, para que los datos sean confiables. Must, 5 pts. AC-04, AC-05, AC-21 (I6).

## Épica E2 Catálogo y localización

- **HU-05** (#9) Como supervisor, quiero registrar productos con SKU, nombre, categoría, unidad, dimensiones, peso y stock mínimo, para controlar cualquier tipo de mercancía; incluye el indicador permite_decimales (por defecto no, P-09) y rechaza con 409 un cambio de peso o medidas que exceda la capacidad de un nivel (P-12). Must, 5 pts. AC-07, AC-08, AC-57, AC-58, AC-60.
- **HU-06** (#10) Como supervisor, quiero editar el stock mínimo de un producto, para ajustar cuándo se me alerta. Must, 2 pts. AC-11.
- **HU-07** (#11) Como operario, quiero buscar un producto y ver su zona, pasillo, estante y nivel, para encontrarlo en menos de 30 segundos. Must, 5 pts. AC-29, AC-23.
- **HU-08** (#12) Como consulta, quiero ver la disponibilidad de un producto sin poder modificarla, para decidir compras sin riesgo de alterar datos. Must, 2 pts. AC-23, AC-04, AC-29, AC-79 (D-15: consulta ve la disponibilidad sin botones de acción; 403 si intenta una acción).

## Épica E3 Movimientos y trazabilidad

- **HU-09** (#13) Como operario, quiero registrar una entrada de mercancía en un nivel, para que el stock se actualice al instante. Must, 5 pts. AC-12, AC-17, AC-18, AC-57, AC-58 (P-09).
- **HU-10** (#14) Como operario, quiero registrar una salida, para descontar lo despachado sin dejar stock negativo. Must, 3 pts. AC-13, AC-14, AC-18, AC-57, AC-58 (P-01: 400 por stock insuficiente; P-09).
- **HU-11** (#15) Como operario, quiero trasladar mercancía entre ubicaciones, para reorganizar el almacén con trazabilidad. Must, 5 pts. AC-15, AC-16, AC-17.
- **HU-12** (#16) Como supervisor, quiero que los movimientos no se puedan editar ni borrar (405 para todos los roles, P-06), para garantizar la trazabilidad. Must, 2 pts. AC-19, AC-18 (D-15: PUT, PATCH y DELETE sobre /movimientos/{id} responden 405, probado en tests/test_movimientos.py).
- **HU-13** (#17) Como supervisor, quiero corregir un movimiento con un ajuste que lo referencie y tenga motivo, para arreglar errores sin perder historia. El ajuste es siempre el inverso total, único por movimiento y no ajustable; la pantalla explica el flujo "eran 8, no 10" (P-08). Must, 5 pts. AC-20, AC-21, AC-61, AC-62.
- **HU-14** (#18) Como supervisor, quiero consultar el historial filtrando por producto, ubicación, usuario, tipo y fechas, para explicar diferencias de inventario; consulta lo ve en solo lectura (P-07b). Must, 5 pts. AC-22, AC-73.

## Épica E4 Dashboard y alertas

- **HU-15** (#19) Como supervisor, quiero ver la ocupación general y por zona, para saber dónde hay espacio. Must, 5 pts. AC-24, AC-28.
- **HU-16** (#20) Como supervisor, quiero ver una alerta apenas un producto baja del mínimo, para evitar quiebres de stock. Must, 5 pts. AC-26, AC-27, AC-25.
- **HU-17** (#21) Como consulta, quiero ver el dashboard con movimientos recientes, para tener visión de gerencia. Should, 2 pts. AC-25, AC-28.

## Épica E5 Reportes

- **HU-18** (#22) Como supervisor, quiero generar el reporte de disponibilidad de inventario, para saber qué hay, cuánto y dónde. Must, 5 pts. AC-30, AC-33.
- **HU-19** (#23) Como supervisor, quiero generar el reporte de reposición con cantidad sugerida, para decidir qué comprar. Must, 5 pts. AC-31, AC-56, AC-33, AC-73 (el operario no ve reportes, P-07a).
- **HU-38** (#39) Como administrador, quiero configurar el factor de reposición (factor_reposicion, por defecto 2, mínimo 1) en la tabla configuracion con GET/PUT /api/v1/configuracion (solo admin), para ajustar la cantidad sugerida a la realidad del negocio; cantidad a reponer = stock_minimo × factor_reposicion − stock_actual. Should, 3 pts. AC-56, AC-77 (P-10, D-15).
- **HU-20** (#24) Como consulta (compras), quiero exportar los reportes a CSV, Excel y PDF, para compartirlos y trabajarlos fuera del sistema. Must, 5 pts. AC-32, AC-33.

## Épica E6 IA generativa

- **HU-21** (#25) Como operario, quiero que la IA me sugiera dónde guardar la mercancía según rotación, tamaño, peso y capacidad, para ahorrar espacio y recorridos; la rotación se clasifica ABC por salidas de los últimos 30 días (P-16) y consulta no pide sugerencias (P-07c). Must, 8 pts. AC-34, AC-35, AC-37, AC-70, AC-73.
- **HU-22** (#26) Como operario, quiero confirmar o ignorar la sugerencia de la IA, para que nada se mueva sin mi decisión. Must, 3 pts. AC-36, AC-80 (D-15: ignorar con POST /ia/sugerencias/{id}/ignorar; ia_consultas.resultado_sugerencia pendiente/aceptada/ignorada).
- **HU-23** (#27) Como operario, quiero preguntar en lenguaje natural por el inventario, para obtener respuestas sin conocimientos técnicos; consulta también puede usar el chat (P-05). Must, 8 pts. AC-38, AC-40, AC-41, AC-72.
- **HU-24** (#28) Como consulta, quiero que la IA diga cuando no tiene información, para no recibir datos inventados. Must, 3 pts. AC-39, AC-38.

## Épica E7 Almacén 3D

- **HU-25** (#29) Como operario, quiero navegar el almacén 3D, para recorrerlo visualmente desde el navegador. Must, 8 pts. AC-42, AC-43, AC-50, AC-49, AC-74 (P-03: sin layout publicado se muestra un aviso, no un error).
- **HU-26** (#30) Como operario, quiero buscar un producto y verlo resaltado en su estante y nivel con el camino más corto desde la entrada (A* sobre pasillos, P-14; si no hay camino, aviso), para llegar rápido a él. Must (indicador I8), 8 pts. AC-44, AC-67.
- **HU-27** (#31) Como supervisor, quiero ver la ocupación por colores en 3D, para detectar de un vistazo dónde hay espacio (color sobre el porcentaje redondeado a 1 decimal, P-11). Should, 3 pts. AC-45.
- **HU-28** (#32) Como operario, quiero ver resaltadas en 3D las ubicaciones sugeridas por la IA, para guardar la mercancía nueva sin dudas. Should, 3 pts. AC-46.
- **HU-29** (#33) Como operario, quiero seleccionar un estante o nivel y ver contenido, capacidad y últimos movimientos, para tener contexto sin salir de la vista. Should, 5 pts. AC-47.
- **HU-30** (#34) Como supervisor, quiero que el 3D se actualice solo tras un movimiento (SSE en GET /api/v1/almacen/eventos, sin WebSocket, menos de 5 s; reconexión con una sola carga de estado, P-02; polling cada 3 s solo como respaldo si SSE falla, D-15), para ver siempre el estado real. Must (indicador I9), 5 pts. AC-48, AC-63, AC-75, AC-76, AC-81.
- **HU-31** (#35) Como administrador, quiero pedir a la IA un nuevo layout cuando cambio la distribución física, para no dibujarlo a mano: el admin registra jerarquía, medidas y entrada; la IA propone las posiciones (x, z, rotación) (P-13). Must, 8 pts. AC-54, AC-55, AC-51, AC-71.
- **HU-32** (#36) Como administrador, quiero revisar, validar y publicar el layout (una versión publicada y un borrador como máximo), para que solo un modelo aprobado llegue a los usuarios; el admin edita posiciones del borrador (P-13), el borrador solo lo ve el admin (P-07d) y las validaciones extra son advertencias (P-15). Must, 5 pts. AC-51, AC-52, AC-53, AC-65, AC-66, AC-68.

## Won't (por ahora, fuera del alcance de outcome.md)

- **HU-33** Varios almacenes o sucursales. Won't.
- **HU-34** Integración con ERP, facturación, compras o ventas. Won't.
- **HU-35** RFID, VR/AR, generación del modelo desde escaneos y seguimiento en tiempo real de personas/montacargas. Won't.
- **HU-41** Restaurar una versión archivada del layout (P-04: queda fuera del alcance por ahora). Won't.

## Could

- **HU-36** (#37) Como consulta, quiero ver la vista 3D del almacén en modo solo lectura con la ocupación, para entender el almacén sin entrar al sistema operativo; sin botones de acción y con 403 del backend si intenta una acción (D-15). Could, 3 pts. AC-50, AC-45, AC-79.
- **HU-37 [DERIVADO]** (#38) Como administrador, quiero un aviso cuando el layout publicado quedó desactualizado (cambia el conjunto de niveles activos o no coincide estructura_hash, P-17), para saber cuándo proponer uno nuevo; el mensaje es exactamente "Layout desactualizado: genera uno nuevo" (D-15). Could, 3 pts. AC-55, AC-71, AC-78.
- **HU-40** (#41) Como administrador, quiero consultar en solo lectura las versiones archivadas del layout, para revisar la historia de cambios (P-04; sin restaurar, HU-41) mediante GET /almacen/layout/versiones y GET /almacen/layout/{id} (D-15). Could, 2 pts. AC-64.

## Épica E8 Configuración del sistema (nueva por P-15, P-16; tabla configuracion por D-15)

- **HU-39** (#40) Como administrador, quiero configurar el ancho mínimo de pasillo (ancho_min_pasillo_m, 2,5 m por defecto) y la ventana de rotación (ventana_rotacion_dias, 30 por defecto, 1..365) en la tabla configuracion con GET/PUT /api/v1/configuracion (solo admin; 403 al resto, 422 fuera de rango; D-15), para que las advertencias del layout y la clasificación ABC se ajusten a mi almacén (retail con pasillos de 1,2 m sin advertencias falsas). Should, 3 pts. AC-69, AC-70, AC-68, AC-77.

## Épica transversal de calidad (no funcional, Must)

Los AC de rendimiento (AC-29, AC-33, AC-44, AC-48, AC-49) se verifican con pruebas de carga y datos de prueba; no se crean historias propias.

## Tareas del director (DIR-XX)

Plan de 20 tareas pedido por el director el 2026-12-14. Nomenclatura `DIR-XX` y label `origen: director`. Si la tarea ya estaba cubierta por historias, no se duplicó.

| DIR | Tarea | Área | Agente | Issue |
|---|---|---|---|---|
| DIR-01 | Specs iniciales y backlog | docs | analista-pm, arquitecto | #42 (lo cierra el PR #4) |
| DIR-02 | Esqueleto backend, frontend y Docker | devops | devops-docs | #43 |
| DIR-03 | Despliegue inicial en Easypanel | devops | humano + devops-docs | #44 |
| DIR-04 | Autenticación JWT y roles | backend | backend-dev | equivale a #7 (HU-03), #8 (HU-04) |
| DIR-05 | Gestión de usuarios (admin) | backend, frontend | backend-dev | equivale a #5 (HU-01) |
| DIR-06 | Configuración del almacén: medidas, zonas, pasillos, estantes, niveles y capacidades | backend | backend-dev | equivale a #6 (HU-02); parámetros en #40 (HU-39) |
| DIR-07 | CRUD de productos | backend | backend-dev | equivale a #9 (HU-05), #10 (HU-06), #11 (HU-07) |
| DIR-08 | Movimientos: entrada, salida, traslado, historial con filtros | backend | backend-dev | equivale a #13, #14, #15, #16, #18 (HU-09..HU-12, HU-14) |
| DIR-09 | Corrección de movimientos (AJUSTE) por supervisor | backend | backend-dev | equivale a #17 (HU-13) |
| DIR-10 | Seed de datos demo | backend | backend-dev | #45 |
| DIR-11 | Dashboard: ocupación, bajo mínimo, movimientos recientes | backend, frontend | backend-dev, ux-frontend | equivale a #19, #20, #21 (HU-15..HU-17) |
| DIR-12 | Reportes de disponibilidad y reposición exportables (CSV, Excel, PDF) | backend | backend-dev | equivale a #22, #23, #24 (HU-18..HU-20) |
| DIR-13 | Servidor MCP con herramientas de inventario | ia | backend-dev | #46 |
| DIR-14 | Chat en lenguaje natural y sugerencia de ubicación | ia | backend-dev | equivale a #25, #26, #27, #28 (HU-21..HU-24) |
| DIR-15 | Layout 3D: propuesta por IA, validación, fallback y aprobación del admin | ia, backend | backend-dev | equivale a #35 (HU-31), #36 (HU-32); el fallback no tiene AC propio |
| DIR-16 | Visor 3D: navegación, colores de ocupación, selección de estante, actualización en vivo | frontend | ux-frontend | equivale a #29, #31, #33, #34 (HU-25, HU-27, HU-29, HU-30) |
| DIR-17 | Búsqueda en 3D con resaltado y ruta más corta; sugerencias de la IA resaltadas | frontend, backend | ux-frontend, backend-dev | equivale a #30 (HU-26), #32 (HU-28) |
| DIR-18 | Frontend: resto de pantallas y menú por rol | frontend | ux-frontend | #47 |
| DIR-19 | Pruebas, CI y medición de indicadores | test | qa-tester | #48 |
| DIR-20 | Documentación final, CHANGELOG y AI log | docs | devops-docs | #49 |

## Decisiones del director (2026-12-14)

1. `specs/business-rules.md` ya existe y es la fuente de las reglas de negocio (RN-01..RN-12) y de las decisiones P-01..P-18; CLAUDE.md las resume.
2. Equipo estándar (I10): 8 GB RAM, CPU 4 núcleos, GPU integrada, Chrome o Edge actual, 1920x1080 (AC-49).
3. Volúmenes: 1000 productos (AC-29); 5000 productos y 50 000 movimientos (AC-33); unas 2000 ubicaciones como referencia 3D (AC-43, AC-49).
4. "Pocos segundos" (I9) = 5 s, SSE en GET /api/v1/almacen/eventos, WebSocket fuera; polling cada 3 s solo como respaldo si SSE falla (AC-48, AC-81, P-02, D-15); la reconexión pide el estado completo una sola vez (AC-63).
5. Supervisor: solo corrige vía AJUSTE (RN-12); no hay aprobación previa de movimientos (AC-20).
6. Cantidad sugerida = max(0, stock_minimo x factor - stock_actual), factor por defecto 2 configurable por el admin (AC-56, HU-38, Should); el factor debe ser >= 1 (P-10).
7. Colores: verde < 70 %, amarillo 70-90 % con bordes incluidos, rojo > 90 % (AC-45, RN-11); se clasifica sobre el porcentaje redondeado a 1 decimal (P-11).
8. Ocupación del nivel = mayor porcentaje entre kg y m³ (AC-24, AC-45).
9. El supervisor NO gestiona ubicaciones; solo el admin (AC-09).
10. Traslado parcial o AJUSTE que supere capacidad o deje stock negativo se rechaza (AC-14, AC-20).
11. Segundo borrador de layout: HTTP 409 pidiendo publicar o descartar el actual (AC-53).
12. AC-37, AC-41, AC-54, AC-55 y HU-37 se mantienen, marcados [DERIVADO]; el director los confirmó en bloque el 2026-12-14.
13. El operario puede confirmar sugerencias; el camino más corto va sobre los pasillos del layout desde la entrada (AC-36, AC-44).
14. HU-26 y HU-30 suben a Must; HU-27, HU-28 y HU-29 quedan Should.

15. Decisiones P-01..P-18 aplicadas a los AC (2026-12-14): 400 vs 409 (P-01), solo SSE (P-02), una publicada y un borrador (P-03), estado archivado de solo lectura sin restaurar (P-04, HU-40, HU-41 Won't), chat para consulta (P-05), 405 en movimientos (P-06), permisos no explícitos (P-07), AJUSTE total y único (P-08), cantidades NUMERIC(14,3) con permite_decimales (P-09), factor >= 1 (P-10), redondeo de color (P-11), 409 al reducir capacidad o cambiar peso/medidas (P-12), IA propone posiciones (P-13), ruta A* (P-14), advertencias de layout y ancho mínimo configurable (P-15, HU-39), ABC por 30 días (P-16), desactualizado por conjunto de niveles o hash (P-17), prueba de ejemplo test_ac_26_alerta_bajo_minimo (P-18).
16. Estados esperados del 3D (ADR-15 en architecture.md): GET /almacen/layout responde 200 {publicado: false, layout: null, mensaje} cuando no hay versión publicada (AC-42, AC-74), y GET /almacen/ruta responde 200 {encontrada: false, motivo: "sin_camino", mensaje: "No se encontró una ruta por los pasillos"} cuando no hay camino (AC-67).
17. Decisiones D-15 (2026-12-15): 405 en movimientos probado en test_movimientos.py (AC-19); tabla configuracion de una fila con factor_reposicion, ancho_min_pasillo_m y ventana_rotacion_dias, GET/PUT /api/v1/configuracion solo admin (AC-77; reemplaza almacen.* y /configuracion/reposicion); SSE con polling de respaldo (AC-48, AC-81); estructura_hash y mensaje de layout desactualizado (AC-78); versiones archivadas por GET /almacen/layout/versiones y /{id} (AC-64); consulta sin botones y 403 (AC-79); resultado_sugerencia (AC-80).

## Preguntas abiertas

- Ninguna por ahora.
