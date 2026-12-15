---
name: escena-3d-almacen
description: Cómo generar, validar y dibujar el almacén virtual 3D (gemelo digital) del WMS: esquema del layout JSON, propuesta por IA con aprobación del admin, render con React Three Fiber, colores de ocupación, resaltado, selección y ruta más corta. Úsalo en cualquier tarea del 3D.
---
# Almacén 3D en WMS IA

## Layout JSON (metros; origen (0,0) en la esquina de la entrada; y = altura)
{ "version": 3,
  "almacen": {"largo": 40, "ancho": 25, "alto": 8, "entrada": {"x": 0, "z": 12}},
  "zonas":    [{"id": 1, "codigo": "A", "x": 2, "z": 2, "largo": 16, "ancho": 10}],
  "pasillos": [{"id": 1, "zona_id": 1, "x1": 2, "z1": 7, "x2": 18, "z2": 7, "ancho": 3}],
  "estantes": [{"id": 1, "pasillo_id": 1, "x": 4, "z": 5, "largo": 2.4, "fondo": 1,
                "rotacion": 0, "niveles": [{"nivel_id": 1, "numero": 1, "y": 0, "alto": 1.5}]}] }
El esquema vive en backend/app/schemas/layout.py (Pydantic) y frontend/src/almacen3d/types.ts.

## Generación (backend/app/services/layout_service.py)
1. Leer la estructura registrada y sus medidas (herramienta MCP estructura_almacen). El admin
   registra jerarquía, medidas y entrada; la IA solo propone posiciones (x, z, rotación).
2. Pedir al LLM (OpenRouter) el layout en JSON. Prompt: respeta medidas y capacidades, pasillos
   de al menos `configuracion.ancho_min_pasillo_m` (2,5 m por defecto, configurable), estantes alineados
   a su pasillo, zona de alta rotación cerca de la entrada.
3. Validar: Pydantic + validar_layout().
   - Errores bloqueantes (RN-10): cada nivel_id activo exactamente una vez, todo dentro del
     almacén, sin solapes entre estantes (cajas AABB).
   - Advertencias NO bloqueantes (campo `advertencias`): estante que no toca su pasillo
     (ESTANTE_SIN_PASILLO) y pasillo más angosto que `configuracion.ancho_min_pasillo_m`
     (PASILLO_ANGOSTO). No impiden publicar.
4. Si falla: reintentar 1 vez enviando la lista de errores. Si vuelve a fallar: generador
   determinista en grilla (fallback). Anotar en ia_consultas cuál se usó.
5. Guardar como modelos_3d con estado=borrador y `estructura_hash` (zonas, pasillos, estantes y
   niveles con sus medidas, más medidas y entrada del almacén; sin inventario ni configuracion).
   Si el hash actual no coincide con el del publicado, el admin ve "Layout desactualizado: genera
   uno nuevo" (GET /almacen/layout/sincronizacion). Solo admin publica (RN-09). Como máximo una
   publicada y como máximo un borrador; al publicar, la anterior pasa a `archivado` (solo lectura,
   solo admin, no se restaura; se ve con GET /almacen/layout/versiones y /almacen/layout/{id}).

## Render (frontend/src/almacen3d)
- <Canvas> + <OrbitControls>; piso = largo x ancho; estantes y niveles con <Instances> de cajas
  (sin texturas) para cargar en menos de 10 s.
- Color por nivel según ocupación (RN-11): verde < 70 %, amarillo 70-90 % (bordes incluidos),
  rojo > 90 %, clasificado sobre el porcentaje redondeado a 1 decimal. El color llega calculado
  desde el backend (`color` en /almacen/estado); el frontend no recalcula umbrales.
- GET /almacen/layout responde SIEMPRE 200 `{publicado, layout, mensaje}`. Con `publicado: false`
  mostrar `mensaje` como AVISO (no pantalla de error), no montar el <Canvas>, no pedir rutas, y la
  búsqueda 3D muestra el mismo aviso ("Aún no hay un modelo 3D publicado. Un administrador debe
  revisar y publicar una propuesta.").
- La geometría sale del layout publicado. La ocupación sale de GET /almacen/estado y se actualiza
  por SSE (GET /api/v1/almacen/eventos, con `fetch` streaming para enviar Authorization).
  Polling SOLO de respaldo (P-21): mientras SSE no esté conectado (falla el fetch, status != 200
  o conexión caída), la query `almacen-estado` usa `refetchInterval: 3000`; con SSE conectado,
  `refetchInterval: false`. Ninguna otra query del 3D usa `refetchInterval`.
  - `event: inventario` -> invalidar la query `almacen-estado` (una petición por evento).
  - `event: layout` -> recargar GET /almacen/layout.
  - Si se corta la conexión: reconectar con espera creciente (1 s, 2 s, 5 s, máx. 30 s) y, al
    reconectar, pedir GET /almacen/estado UNA sola vez para resincronizar y apagar el polling.
    Si `estado.layout_version` es la dibujada, solo actualizar colores/contenido (no reconstruir
    la escena); si cambió, recargar el layout.
- Clic en un nivel -> panel lateral: contenido, capacidad usada/total y últimos 5 movimientos.
- Búsqueda -> GET /almacen/buscar?q= -> niveles resaltados (contorno pulsante) + cámara que vuela
  hasta ahí + ruta.
- Sugerencias de la IA (/ia/sugerir-ubicacion) -> niveles en color de acento; el usuario confirma
  o ignora (POST /ia/sugerencias/{id}/ignorar).
- Rol consulta: ve el 3D sin botones de acción (no se renderizan); el backend igual responde 403.
- Etiquetas de zona y pasillo con <Text> de drei.

## Ruta más corta (backend/app/services/ruta_service.py)
- Grilla de 0,5 m. Transitables: rectángulos de pasillo del layout + franja libre desde la
  entrada; celdas bajo estantes bloqueadas.
- A* desde la entrada (o desde el nivel elegido como "estoy aquí") hasta la celda de pasillo
  frente al estante destino. Responde siempre 200 {encontrada, motivo, puntos: [[x, z], ...],
  longitud_m, mensaje}. El frontend la dibuja con <Line> de drei.
- Sin camino: {encontrada: false, motivo: "sin_camino", puntos: [], mensaje: "No se encontró una
  ruta por los pasillos"}; se resalta la ubicación sin ruta y se muestra el mensaje como aviso.
  Sin layout publicado: motivo "sin_layout" (mismo aviso que el layout). No es un 422.

## Pruebas
- test_layout_validacion: nivel faltante, duplicado, fuera de límites o solapado -> inválido;
  pasillo de 1,2 m con configuracion.ancho_min_pasillo_m=2,5 -> solo advertencia (sigue válido);
  con ancho_min_pasillo_m=1,2 -> sin advertencia.
- test_ruta: en una grilla conocida, la ruta no cruza estantes y tiene el largo esperado; destino
  encerrado -> encontrada=false.
- Visor (Vitest): sin layout publicado muestra el aviso y no crea meshes; con SSE conectado no
  hay refetchInterval; con SSE caído, refetchInterval = 3000 y se apaga al reconectar.
- test_layout_publicar: operario o supervisor -> 403; admin -> 200 y pasa a publicado.
- Visor (Vitest): con el layout de prueba monta y crea un mesh por nivel.