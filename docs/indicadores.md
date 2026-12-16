# Indicadores de éxito

Medidos el 2026-12-16 en un Mac M1 Pro con las imágenes Docker del proyecto y Chrome. Son tiempos del
sistema en red local: **no incluyen lo que tarda una persona en leer o escribir, ni la latencia de internet**.
Las metas vienen de [specs/outcome.md](../specs/outcome.md) y [specs/acceptance-criteria.md](../specs/acceptance-criteria.md).

| # | Indicador | Meta | Medido | Cómo se midió |
|---|---|---|---|---|
| 1 | Localizar un producto | < 30 s | Pendiente de cronometrar con una persona | Desde el login hasta ver la ubicación en Disponibilidad |
| 2 | Movimientos con usuario, fecha, cantidad y ubicación | 100 % | **100 %** (522 de 522) | Consulta SQL: 0 movimientos con algún dato vacío |
| 3 | Productos bajo mínimo sin alerta | 0 | **0** (8 de 8 con alerta) | Cálculo directo en la base comparado con `GET /alertas/stock-minimo` |
| 4 | Generar un reporte | < 1 min | **< 0,1 s** en JSON, CSV, Excel y PDF | Datos demo, disponibilidad y reposición |
| 5 | La IA no inventa datos | 100 % | Prueba automática en verde | `test_ac_39_producto_inexistente_no_inventa_datos`, con el LLM simulado |
| 6 | Acciones fuera del rol bloqueadas | 100 % | Pruebas en verde | `test_permisos.py` y las pruebas de permisos de cada módulo |
| 7 | El modelo 3D coincide con la estructura | 100 % | **100 %** (54 de 54 niveles) | Niveles del layout publicado comparados con los registrados; layout válido |
| 8 | Encontrar y resaltar en 3D | < 30 s | **0,4 s** de respuesta del sistema | Desde que se escribe el producto hasta ver el resaltado y la ruta |
| 9 | Actualización del 3D tras un movimiento | < 5 s | **0,10 a 0,16 s** (5 movimientos) | 2034 niveles; del envío del movimiento a la escena al día |
| 10 | Carga inicial del visor | < 10 s | **0,48 a 0,49 s** (3 cargas) | 2034 niveles y 50 520 movimientos; 0,40 a 0,58 s sin GPU |

## Límites de estas mediciones

- **Indicador 5:** comprueba que el sistema no inventa cuando las herramientas no encuentran nada. Con un LLM real
  depende además del modelo elegido; no se midió un porcentaje sobre muchas preguntas.
- **Indicadores 8 a 10:** falta repetirlos en el servidor desplegado.
- **Tiempo de respuesta del chat:** con el modelo gratuito de OpenRouter se observaron respuestas de 4,5 a 57 s,
  y el cupo diario gratuito se agota. Con un modelo de pago no se ha medido.

## Cómo repetirlas

- Datos de volumen (indicadores 9 y 10): `python -m app.seed --volumen` en una base **vacía y aparte**. Sus niveles no
  caben en el almacén de la demo: hay que ampliarlo y volver a generar y publicar el layout.
- Pruebas automáticas: `cd backend && pytest -q tests/test_permisos.py tests/test_asistente_ia.py`.
