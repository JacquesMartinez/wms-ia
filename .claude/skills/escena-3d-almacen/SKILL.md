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
1. Leer la estructura registrada y sus medidas (herramienta MCP estructura_almacen).
2. Pedir al LLM (OpenRouter) el layout en JSON. Prompt: respeta medidas y capacidades, pasillos
   de al menos 2,5 m, estantes alineados a su pasillo, zona de alta rotación cerca de la entrada.
3. Validar: Pydantic + validar_layout() -> cada nivel_id exactamente una vez (RN-10), todo dentro
   del almacén, sin solapes entre estantes (cajas AABB), cada estante toca su pasillo.
4. Si falla: reintentar 1 vez enviando la lista de errores. Si vuelve a fallar: generador
   determinista en grilla (fallback). Anotar en ia_consultas cuál se usó.
5. Guardar como modelos_3d con estado=borrador. Solo admin publica (RN-09).

## Render (frontend/src/almacen3d)
- <Canvas> + <OrbitControls>; piso = largo x ancho; estantes y niveles con <Instances> de cajas
  (sin texturas) para cargar en menos de 10 s.
- Color por nivel según ocupación (RN-11): verde < 70 %, amarillo 70-90 %, rojo > 90 %.
- La geometría sale del layout publicado. La ocupación sale de GET /almacen/estado, que se
  refresca cada 3 s con TanStack Query (refetchInterval) o por SSE.
- Clic en un nivel -> panel lateral: contenido, capacidad usada/total y últimos 5 movimientos.
- Búsqueda -> GET /almacen/buscar?q= -> niveles resaltados (contorno pulsante) + cámara que vuela
  hasta ahí + ruta.
- Sugerencias de la IA (/ia/sugerir-ubicacion) -> niveles en color de acento.
- Etiquetas de zona y pasillo con <Text> de drei.

## Ruta más corta (backend/app/services/ruta_service.py)
- Grilla de 0,5 m sobre el piso; celdas bajo estantes bloqueadas.
- A* desde la entrada (o desde el nivel elegido como "estoy aquí") hasta la celda de pasillo
  frente al estante destino. Devuelve [[x, z], ...]. El frontend la dibuja con <Line> de drei.

## Pruebas
- test_layout_validacion: nivel faltante, duplicado, fuera de límites o solapado -> inválido.
- test_ruta: en una grilla conocida, la ruta no cruza estantes y tiene el largo esperado.
- test_layout_publicar: operario o supervisor -> 403; admin -> 200 y pasa a publicado.
- Visor (Vitest): con el layout de prueba monta y crea un mesh por nivel.