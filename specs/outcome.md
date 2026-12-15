## 1. ¿Qué resultado queremos conseguir para el usuario?

### Problema
Muchas empresas controlan su almacén con hojas de cálculo, papel, la memoria del personal o software antiguo que nadie actualiza. Esto pasa igual en las que guardan piezas grandes de maquinaria pesada automotriz y en las de retail con miles de piezas pequeñas. Las consecuencias son:

- **No se sabe con certeza dónde está cada producto** (zona, pasillo, estante y nivel). Se pierde tiempo buscándolo, a veces se compra de nuevo lo que ya había y se cometen errores al despachar.
- **No hay trazabilidad.** Las entradas, salidas y traslados no quedan registrados con quién, cuándo, cuánto y desde/hacia dónde, así que es imposible explicar diferencias de inventario o pérdidas.
- **Hay quiebres de stock** porque nadie detecta a tiempo los productos que bajan del mínimo. Esto frena la operación o hace perder ventas.
- **El espacio se usa mal.** Los productos de alta rotación quedan en ubicaciones lejanas o poco accesibles, y no se sabe qué tan lleno está el almacén ni dónde hay capacidad libre.
- **No hay una vista clara del almacén.** Saber dónde está algo o dónde hay espacio libre exige recorrer el almacén físicamente o tener el plano en la cabeza, y eso hace más lenta la búsqueda y la planificación del espacio.
- **Consultar el inventario requiere conocimientos técnicos** o depende de una sola persona, lo que crea cuellos de botella y riesgo si esa persona falta.
- **No hay control de acceso.** Cualquiera puede modificar la información sin dejar rastro, y por eso los datos dejan de ser confiables.

### Resultado esperado
Que el personal del almacén sepa **en segundos qué hay, cuánto hay y dónde está**, con información confiable y actualizada, que pueda **verlo de forma visual en un almacén virtual 3D** y que tome **mejores decisiones de almacenamiento y reposición** con ayuda de IA generativa.

En concreto, el usuario podrá:

1. **Registrar y ubicar productos** de cualquier tipo, con código/SKU, nombre, categoría, unidad de medida, dimensiones, peso y stock mínimo, en una estructura jerárquica **zona › pasillo › estante › nivel**, donde cada ubicación tiene una capacidad definida.
2. **Registrar entradas, salidas y traslados** entre ubicaciones. El stock se actualiza al instante y se puede consultar un **historial completo de movimientos** (trazabilidad), filtrable por producto, ubicación, usuario, tipo de movimiento y rango de fechas.
3. **Ver un panel (dashboard)** con la **ocupación del almacén** (general y por zona), los **productos bajo stock mínimo** y los movimientos recientes.
4. **Generar reportes**:
   - **Disponibilidad de inventario**: qué hay, cuánto y dónde.
   - **Inventario bajo para reposición**: productos bajo el mínimo y la cantidad sugerida a reponer.
   - Ambos se pueden exportar (por ejemplo, a PDF o Excel/CSV).
5. **Recibir sugerencias de la IA sobre dónde guardar la mercancía**, según su rotación, sus dimensiones o peso y la capacidad disponible de cada ubicación. **La IA sugiere y el usuario confirma**: nunca mueve ni registra nada por su cuenta.
6. **Hacer preguntas sobre el inventario en lenguaje natural**, por ejemplo:
   - *"¿Cuántos filtros de aceite quedan y en qué estante están?"*
   - *"¿Qué productos debo reponer esta semana?"*
   - *"¿Qué zona está más llena?"*
7. **Recorrer un almacén virtual en 3D (gemelo digital)** que la IA genera a partir de la información registrada: forma y medidas del almacén, zonas, pasillos, estantes, niveles, ubicaciones y capacidades. En este espacio virtual el usuario podrá:
   - **Navegar** por el almacén (girar, acercarse, recorrer pasillos) desde el navegador.
   - **Buscar un producto y verlo resaltado** en su estante y nivel exactos, con el camino más corto desde la entrada o desde su posición.
   - **Ver la ocupación por colores** (por ejemplo, verde = libre, amarillo = casi lleno, rojo = lleno) para detectar de un vistazo dónde hay espacio.
   - **Ver resaltadas las ubicaciones que sugiere la IA** para guardar mercancía nueva.
   - **Seleccionar un estante o ubicación** y ver su contenido, su capacidad y sus últimos movimientos.
   - Ver el modelo **actualizado automáticamente** cuando cambia el inventario.
   - Si el Administrador cambia la distribución física, la IA **propone un nuevo modelo** y el Administrador lo revisa y confirma antes de publicarlo.
8. **Trabajar de forma segura** con inicio de sesión y **permisos por rol**: cada usuario solo ve y hace lo que le corresponde.

### Usuarios (roles)
| Rol | Qué necesita lograr | Permisos principales |
|---|---|---|
| **Administrador** | Gestionar usuarios, roles y la configuración del almacén | Crear/editar usuarios y roles; definir la forma y medidas del almacén, zonas, pasillos, estantes, niveles y capacidades; revisar y aprobar el modelo 3D; acceso total |
| **Supervisor / Jefe de almacén** | Controlar ocupación, stock mínimo, reportes y reposición | Gestionar productos y stock mínimo; ver dashboard e historial; generar reportes; usar la IA; navegar el almacén 3D; aprobar o corregir movimientos |
| **Operario / Almacenista** | Registrar entradas, salidas y traslados; saber dónde guardar o buscar | Registrar movimientos; consultar ubicaciones y stock; recibir sugerencias de ubicación de la IA; hacer consultas en lenguaje natural; navegar el almacén 3D |
| **Consulta (compras / gerencia)** | Ver disponibilidad y reportes sin modificar datos | Solo lectura: dashboard, reportes, consultas en lenguaje natural y navegación del almacén 3D |

### Indicadores de éxito
| Indicador | Meta |
|---|---|
| Tiempo para localizar un producto (zona, pasillo, estante y nivel) | **Menos de 30 segundos**, medido con datos reales de inventario |
| Movimientos registrados con usuario, fecha/hora, cantidad y ubicación de origen/destino | **100 %** |
| Quiebres de stock no detectados | **Cero**: alerta visible en cuanto un producto baja del mínimo |
| Tiempo para generar los reportes de disponibilidad y reposición | **Menos de 1 minuto** |
| Respuestas de la IA basadas en los datos reales del inventario | **100 %**: sin datos inventados; si no hay información, la IA lo dice |
| Acciones bloqueadas fuera del rol del usuario | **100 %** de los intentos no autorizados rechazados |
| Coincidencia del modelo 3D con la estructura registrada (zonas, pasillos, estantes, niveles) | **100 %** de las ubicaciones representadas en su posición correcta |
| Tiempo para encontrar y resaltar un producto en la vista 3D | **Menos de 30 segundos** |
| Actualización de la vista 3D tras un movimiento de inventario | **Inmediata o en pocos segundos** |
| Carga inicial del almacén virtual en un equipo de oficina estándar | **Menos de 10 segundos** |

### Alcance
**Incluye:**
- Gestión de **un solo almacén**.
- Catálogo de productos y estructura de ubicaciones (zona › pasillo › estante › nivel) con capacidades.
- Movimientos de entrada, salida y traslado, con historial completo.
- Panel (dashboard) de ocupación y alertas de stock mínimo.
- Reportes de disponibilidad y de reposición.
- Inicio de sesión y control de acceso por roles.
- IA generativa para **sugerir ubicaciones** y responder **consultas en lenguaje natural**.
- **Almacén virtual 3D** generado por la IA a partir de los datos del almacén, navegable desde el navegador, con búsqueda visual de productos, mapa de ocupación por colores y sugerencias de ubicación resaltadas. El modelo se construye con las medidas y posiciones registradas, y el Administrador lo aprueba antes de publicarlo.
- Durante el desarrollo se usan **agentes de IA para generar código, pruebas y documentación**.

**No incluye (por ahora):**
- Varios almacenes o sucursales.
- Facturación, compras o ventas.
- Integración con ERP u otros sistemas externos.
- Lectores RFID.
- Realidad virtual o aumentada con visores o lentes especiales.
- Generar el modelo a partir de escaneos, fotos o video del almacén real.
- Seguimiento en tiempo real de personas o montacargas dentro del almacén.