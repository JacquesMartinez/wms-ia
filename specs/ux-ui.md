# UX/UI – pantallas Login y Usuarios

Principios: operario de pie o con tablet, botones grandes (alto mínimo ~48 px), pocos clics,
estados de carga, vacío y error en cada vista, mensajes del backend en español.

## Login
- Campos usuario (se normaliza a minúsculas) y contraseña; el error del backend (401) se muestra bajo el formulario.
- Sesión (token y usuario) en `localStorage` (`wms_token`, `wms_usuario`). Cualquier 401 fuera del login cierra la sesión y lleva a `/login`.
- Tras ingresar se vuelve a la ruta que se intentó abrir (o `/`).

## Rutas y menú
- Sin sesión toda ruta redirige a `/login`. Rutas por rol según `src/auth/permissions.ts`; sin permiso se muestra "Acceso denegado" dentro del Layout.
- Cabecera: nombre y rol del usuario, botón "Cerrar sesión". Enlace "Usuarios" solo para admin.

## Usuarios (solo admin)
- Tabla (usuario, nombre, rol, activo, creado), filtros por rol y estado, paginación de 10 con Anterior/Siguiente.
- "Nuevo usuario" (usuario, nombre, contraseña 8..72, rol) y "Editar" (nombre y rol) usan el mismo formulario en línea; errores 409/422 se muestran dentro del formulario.
- Los 422 de validación se muestran como "Campo: motivo". Al abrir la app y tras editar al propio usuario se revalida con `GET /auth/me` (rol degradado o 401 cierran el acceso).
- Activar/desactivar pide confirmación; un 409 (p. ej. último administrador activo) se muestra sobre la tabla.
