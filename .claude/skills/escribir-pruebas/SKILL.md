---
name: escribir-pruebas
description: Cómo escribir pruebas unitarias y de integración del WMS con pytest (fixtures, BD de prueba, tokens por rol) y Vitest. Úsalo al crear o revisar pruebas.
---
# Escribir pruebas en WMS IA

## Backend (pytest)
- tests/conftest.py ya define: `db` (SQLite en memoria, tablas creadas por test),
  `client` (TestClient con override de get_db) y `token(rol)` que devuelve headers
  Authorization para admin, supervisor, operario y consulta.
- Una prueba = un comportamiento. Nombre: test_<qué>_<condición>_<resultado>.
  Ej.: test_salida_stock_insuficiente_devuelve_409.
- Si cubre un criterio de aceptación: test_ac_05_alerta_bajo_minimo.
- Patrón AAA: Arrange (crear datos con factories de tests/factories.py), Act (llamar al
  endpoint o servicio), Assert (código HTTP + cuerpo + estado en BD).
- Para reglas de negocio, prueba el servicio directamente (unitaria) Y el endpoint (integración).
- Permisos: usa @pytest.mark.parametrize("rol,esperado", [("admin",201),("consulta",403)...]).
- IA: mockea el cliente del LLM (monkeypatch) y verifica que se llamaron las herramientas MCP
  correctas; las herramientas MCP se prueban contra la BD de prueba sin LLM.
- Nunca uses la BD de producción ni API keys reales en pruebas.

## Frontend (Vitest + Testing Library)
- Archivo junto al componente: Pagina.test.tsx.
- Mockea la API con vi.mock("../api/...").
- Prueba lo que ve el usuario: textos, botones visibles por rol y mensajes de error.

## Antes de entregar
`pytest -q --cov=app --cov-report=term-missing` (meta: más de 70 % en services/) y `npm test`.