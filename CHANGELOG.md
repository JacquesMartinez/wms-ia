# Changelog

Todos los cambios relevantes de este proyecto se documentan aquí.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto usa
[Versionado Semántico](https://semver.org/lang/es/).

Fuentes: `git log --oneline` y `gh pr list --state all` del repositorio. El número entre paréntesis
(`#N`) es el del pull request en GitHub. Los PR #66, #67 y #68 estaban abiertos cuando se escribió esta
versión.

## [Sin publicar]

## [1.1.0] - 2026-12-16

### Añadido

- Pantalla Productos (admin y supervisor): registrar, editar, buscar, filtrar, desactivar y reactivar (#72).
- Pantalla Ubicaciones (admin): datos del almacén y estructura zona, pasillo, estante y nivel con su capacidad (#72).
- `GET /api/v1/productos/categorias`, de solo lectura (#72).

### Cambiado

- Rediseño visual: menú lateral por rol, fuentes servidas por la app y componentes base comunes (#71).
- El visor 3D encuadra el almacén completo con cualquier proporción de pantalla (#71).

## [1.0.1] - 2026-12-16

### Añadido

- Conclusión del director en el registro de IA (#74).

## [1.0.0] - 2026-12-16

Primera versión completa: gestión de un almacén con trazabilidad, reportes, asistente de IA y
almacén virtual 3D.

### Añadido

**Autenticación, roles y usuarios** (#52, #53)
- Inicio de sesión con JWT y contraseñas con bcrypt (8 a 72 bytes), `GET /auth/me` y revalidación de la sesión en la app.
- Cuatro roles (admin, supervisor, operario, consulta) con la matriz de permisos de `specs/api.md` y una guardia global que rechaza con 403 toda escritura del rol consulta (RN-08).
- Comando `python -m app.crear_admin` para crear el primer administrador.
- CRUD de usuarios solo para admin, con protección del último administrador activo, y pantallas de Login y Usuarios.
- Variable `ENTORNO`: en `produccion` la API no arranca con un `JWT_SECRET` por defecto o menor de 32 bytes.

**Almacén, ubicaciones y configuración** (#54)
- Estructura zona, pasillo, estante y nivel con capacidad en kg y m³, y árbol de ubicaciones con el porcentaje y el color de ocupación (RN-11: verde, amarillo, rojo).
- Datos del almacén (medidas y entrada) y tabla `configuracion` de una sola fila (factor de reposición, ancho mínimo de pasillo, ventana de rotación), editable solo por el admin.
- Errores 422 en español con el formato "campo: mensaje" y conversión de `IntegrityError` a 409.

**Productos y stock** (#55)
- CRUD de productos con baja lógica, stock mínimo, cantidades enteras o decimales (`NUMERIC(14,3)`) y búsqueda por nombre o SKU con índice trigram en PostgreSQL.
- Consulta de stock por producto y por ubicación, con la ruta "Zona › Pasillo › Estante › Nivel".
- Rechazo (409) de cambios de peso, medidas o capacidad que dejarían un nivel por encima de su capacidad.

**Movimientos y trazabilidad** (#56)
- Entradas, salidas y traslados con las reglas RN-01 a RN-05 (stock no negativo, origen distinto de destino, capacidad, inmutabilidad, usuario y fecha UTC).
- Corrección con un movimiento AJUSTE que referencia al original y lleva motivo, solo para supervisor y admin (RN-12), en `POST /movimientos/{id}/corregir`.
- Inmutabilidad reforzada con un trigger de PostgreSQL y 405 para editar o borrar movimientos.
- Historial paginado y filtrable por producto, ubicación, usuario, tipo y fechas.

**Datos demo** (#57)
- `python -m app.seed`: 4 usuarios demo, 3 zonas, 6 pasillos, 18 estantes, 54 niveles, 60 productos y unos 520 movimientos de los últimos 30 días creados por el servicio de movimientos; idempotente y reanudable.
- Opción `--volumen` para una base de rendimiento (5000 productos y 50 000 movimientos).

**Dashboard y alertas** (#58)
- Ocupación general y por zona, productos bajo el stock mínimo (RN-06), movimientos de hoy y los 10 últimos, con pantalla de inicio para los cuatro roles.
- Evento `alerta_stock` cuando un producto cruza el mínimo en cualquier sentido.

**Reportes** (#59, #68)
- Reportes de disponibilidad y de reposición en JSON, CSV, Excel y PDF, con filtros y la cantidad sugerida según el factor configurable.
- Protección contra inyección de fórmulas en CSV y Excel, y cabecera `X-Tiempo-Generacion-Ms`.
- Pantallas de Reportes, Disponibilidad (búsqueda con "Ver en 3D") e Historial con corrección de movimientos (#68).

**Asistente de IA y servidor MCP** (#61)
- Servidor MCP propio con 9 herramientas de solo lectura que corre dentro de la API con transporte en memoria; el LLM nunca recibe ni genera SQL.
- `POST /ia/chat` con bucle de herramientas, límite de 20 consultas por minuto por usuario, auditoría en `ia_consultas` y 503 en español si el LLM falla.
- Cliente de LLM único (`openrouter`, `ollama` o `mock`) y pantalla Asistente IA con el botón "Ver en 3D".

**Sugerencia de ubicación con IA** (#62, #67)
- `POST /ia/sugerir-ubicacion` con ranking determinista (rotación ABC, espacio y cercanía a la entrada), elección y justificación del LLM validadas por el servidor, y respaldo determinista sin LLM.
- Confirmar o ignorar la sugerencia: el movimiento solo se crea cuando el usuario confirma (RN-07).
- Pantalla Registrar movimiento con "Sugerir con IA"; en el visor 3D las ubicaciones sugeridas salen numeradas (#67).

**Almacén 3D** (#63, #66, #67)
- Propuesta de layout por IA con un reintento y generador determinista de respaldo; validación RN-10, borrador único, publicación solo por el admin, versiones y aviso de layout desactualizado (#63).
- Pantalla Revisión del modelo 3D para el admin: errores y advertencias, publicar, descartar y versiones (#63).
- Visor 3D para los cuatro roles, dibujado solo desde el layout publicado, con colores de ocupación, panel de nivel y actualización en vivo por SSE con polling de respaldo (#66).
- `GET /almacen/estado` y `GET /almacen/eventos` (SSE con ping cada 25 s) (#66).
- Buscador de productos con resaltado, ruta más corta desde la entrada o desde "Estoy aquí" (A* en grilla de 0,5 m) y sugerencias resaltadas (#67).

**Infraestructura, CI y despliegue** (#50, #64, #65)
- Dockerfiles del backend (Python 3.12, usuario no root, `alembic upgrade head` al arrancar, un worker de uvicorn) y del frontend (build de Vite y nginx), y `docker-compose.yml` con `db`, `api` y `web`.
- nginx con proxy de `/api/`, SSE sin búfer, 300 s para la propuesta de layout e `index.html` sin caché.
- Endpoints `GET /api/v1/salud` (estado de la base de datos) y `GET /api/v1/health`.
- CI en GitHub Actions: `ruff` y `pytest` con PostgreSQL 16 en paralelo, `oxlint`, Vitest y build del frontend, y el check `tests` que exige la regla de `main` (#65).
- Primera versión llevada a `main` (#64, "release: primer deploy").

**Documentación y proceso** (#1, #2, #3, #4, #51, #60)
- Siete agentes y cuatro skills en `.claude/`.
- Especificaciones: resultado esperado, 81 criterios de aceptación, backlog, reglas de negocio RN-01 a RN-12, modelo de datos, API, arquitectura con 15 decisiones, IA y MCP, almacén 3D y UX.
- Registro de uso de IA (`specs/ai-log.md`), README, plan de pruebas y diagramas de arquitectura original y final.

### Cambiado

- La rotación ABC se calcula con las unidades salidas en la ventana, no con el número de movimientos.
- Los estados esperados del 3D ("no hay layout", "no hay ruta") responden 200 con una bandera en lugar de 404 o 422 (ADR-15).
- Las sugerencias usan la distancia real a la entrada calculada con la ruta más corta (#67).

### Corregido

- Interbloqueo en PostgreSQL entre dos entradas simultáneas al mismo nivel: los niveles se bloquean con `FOR NO KEY UPDATE`; y al eliminar un nivel durante una entrada (#65, #66).
- `alerta_stock` se publica una sola vez al cruzar el mínimo: el producto se bloquea con `FOR UPDATE` (#58).
- "Movimientos de hoy" corta el día en la zona horaria del almacén y no en UTC (#58).
- Layout 3D: se revalida tras redondear las medidas, se muestran los errores RN-10 al fallar la publicación y se limita el reintento del LLM (#63).
- Visor 3D: el panel del nivel se resincroniza tras un corte del SSE, girar la cámara ya no selecciona un nivel y los streams se cierran al apagar la API (#66).
- Sugerencias: una respuesta tardía se descarta si el formulario cambió y el nivel sin ruta a la entrada deja de favorecerse en la clase C (#67).
- nginx vuelve a resolver la dirección de la API cada 10 s: ya no da 502 cuando se recrea el contenedor (#67).
- Seed: retoma corridas interrumpidas y aborta ante datos ajenos (#57).

### Seguridad

- El LLM solo accede a los datos con herramientas MCP de solo lectura (sesión `READ ONLY`); los datos del producto llegan al LLM como JSON delimitado y recortado contra la inyección de instrucciones (#62).
- CORS sin credenciales ni comodín; el secreto JWT se valida en producción.
- Exportaciones CSV y Excel con protección contra fórmulas.
- `.env` fuera del repositorio; `.env.example` sin valores reales.
