![CI](https://github.com/JacquesMartinez/wms-ia/actions/workflows/ci.yml/badge.svg?branch=develop)

# wms-ia
WMS con IA generativa y multiagentes - Proyecto Final Tópicos Especiales II UTP

## Datos demo

`cd backend && python -m app.seed` (en Docker: `docker exec wms-ia-api-1 python -m app.seed`).
Es idempotente: se puede correr varias veces. `--volumen` añade datos de rendimiento.
Detalle en `specs/data-model.md` (Datos semilla).

Usuarios demo (contraseñas públicas de demostración, no son secretos reales):

| Usuario | Rol | Contraseña |
|---|---|---|
| `admin` | admin | `Admin-demo-2026` |
| `supervisor` | supervisor | `Supervisor-demo-2026` |
| `operario` | operario | `Operario-demo-2026` |
| `consulta` | consulta | `Consulta-demo-2026` |

Si un usuario ya existe (por ejemplo un `admin` creado con `crear_admin`), el seed no lo toca ni
cambia su clave.
