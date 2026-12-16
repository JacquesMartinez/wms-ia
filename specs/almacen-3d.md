# Almacén virtual 3D (gemelo digital) generado por IA

La IA no dibuja el 3D: **propone un layout**, es decir, un JSON con la posición y las medidas de
cada zona, pasillo, estante y nivel. El backend valida ese JSON, el administrador lo aprueba y el
frontend lo dibuja siempre igual a partir de él. Así se cumple el indicador "100 % de ubicaciones
en su posición correcta": el validador lo comprueba antes de publicar. El esquema completo está en
la skill `escena-3d-almacen`.

## Ciclo de vida del modelo 3D

1. El admin registra o cambia la estructura en *Configuración del almacén* y pulsa **Generar con IA**.
2. `layout_service` llama a la herramienta MCP `estructura_almacen` y le pide a OpenRouter el
   layout en JSON (`response_format` JSON, `temperature=0`).
3. `validar_layout()` aplica RN-10. Si falla, se reintenta una vez con los errores. Si vuelve a
   fallar, se usa el generador determinista en grilla (fallback).
4. Se guarda como **borrador** en `modelos_3d` (`origen` = ia o fallback).
5. El admin ve el borrador junto al publicado y elige **Publicar** o **Descartar** (RN-09). Al
   publicar, el anterior pasa a archivado.
6. Todos los usuarios ven siempre la versión publicada.

## Endpoints

| Método y ruta | Rol | Qué hace | Issue |
|---|---|---|---|
| `GET /api/v1/almacen/layout` | Todos | Layout publicado (geometría) | #29, #37 |
| `GET /api/v1/almacen/estado` | Todos | Ocupación y color por nivel | #31 |
| `GET /api/v1/almacen/eventos` | Todos | Stream SSE: emite `estado_cambiado` con los niveles afectados tras cada movimiento y `layout_publicado` al publicar | #34 |
| `GET /api/v1/almacen/niveles/{id}` | Todos | Contenido, capacidad usada/total y últimos 5 movimientos del nivel | #33 |
| `GET /api/v1/almacen/buscar?q=` | Todos | Niveles donde está el producto + ruta desde la entrada (`?desde=nivel_id` opcional) | #30 |
| `POST /api/v1/almacen/layout/generar` | Admin | Pide a la IA un nuevo borrador | #35 |
| `GET /api/v1/almacen/layout/borrador` | Admin | Borrador actual con su resultado de validación | #36 |
| `POST /api/v1/almacen/layout/{id}/publicar` | Admin | Publica el borrador y archiva el anterior | #36 |
| `GET /api/v1/almacen/layout/estado` | Admin | `{"desactualizado": true}` si el `estructura_hash` actual no coincide con el del layout publicado | #38 |
| `GET /api/v1/almacen/layout/versiones` y `/{id}` | Admin, supervisor | Versiones archivadas en solo lectura | #41 |

## Actualización inmediata por SSE (#34)

La geometría solo cambia al publicar un layout, pero los colores y el contenido cambian con cada
movimiento.

- **Backend:** al confirmar un movimiento, el servicio publica un evento en una cola en memoria
  (`asyncio.Queue` por cliente). `GET /almacen/eventos` devuelve un `StreamingResponse` con
  `media_type="text/event-stream"` que envía `event: estado_cambiado` y
  `data: {"niveles": [12, 15]}`, además de un comentario `: ping` cada 15 s para mantener viva la
  conexión. Con una sola instancia de `wms-api` esto basta; no hace falta Redis.
- **Auth:** `EventSource` no envía headers. En vez de poner el JWT en la URL (quedaría en los logs
  de nginx), el frontend pide `POST /almacen/eventos/ticket` con su JWT y recibe un ticket de un
  solo uso válido 60 s. Luego abre `/almacen/eventos?ticket=...` y el backend lo valida y lo
  descarta.
- **Frontend:** al recibir el evento, `queryClient.invalidateQueries(["almacen-estado"])`. Si la
  conexión se cae, pide un ticket nuevo y, mientras tanto, se activa el respaldo
  `refetchInterval: 5000`.
- **nginx:** el bloque `location /api/v1/almacen/eventos` con `proxy_buffering off` ya está en la
  plantilla `frontend/nginx/default.conf.template`. Sin él, nginx retiene los eventos.

## Layout desactualizado (#38) y versiones (#41)

`estructura_hash` = SHA-256 del JSON ordenado de zonas, pasillos, estantes y niveles con sus
medidas. Se guarda al generar el layout y se compara al consultar `/layout/estado`. Si cambió, la
pantalla de Revisión del modelo 3D muestra el aviso "Layout desactualizado: genera uno nuevo" y el
botón "Generar con IA". Las versiones archivadas se abren en el mismo visor, en modo solo lectura y
sin colores de ocupación en vivo.

## Conexión con la IA conversacional

Cuando el chat responde con ubicaciones (por ejemplo, "¿dónde están los filtros de aceite?"), el
endpoint `/ia/consulta` devuelve también los `nivel_id`. El frontend muestra un botón **Ver en 3D**
que abre el visor con esos niveles resaltados y la ruta. Pasa lo mismo con las 3 ubicaciones de
`/ia/sugerir-ubicacion`.

## Rendimiento (meta: carga en menos de 10 s)

Usa cajas simples sin texturas, `<Instances>` para los niveles y `dpr={[1, 2]}` en el `<Canvas>`.
Carga el visor con `React.lazy` para que el resto de la app no espere a three.js. Con 54 niveles
esto carga en 1–2 s en un equipo de oficina.
