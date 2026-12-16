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
  Ej.: test_salida_stock_insuficiente_devuelve_400.
- Si cubre un criterio de aceptación: test_ac_26_alerta_bajo_minimo.
- Códigos esperados (specs/api.md): 400 regla de inventario (RN-01, RN-03, AJUSTE inválido),
  409 solo conflictos de estado o unicidad, 422 validación, 403 rol sin permiso.
  PUT/PATCH/DELETE sobre /api/v1/movimientos/{id} -> 405 para TODOS los roles, incluido consulta
  (no esperes 403 ahí).
- Cantidades con `Decimal("10.000")`, nunca float; incluye un caso de decimales en un producto
  con `permite_decimales=False` -> 422.
- Patrón AAA: Arrange (crear datos con factories de tests/factories.py), Act (llamar al
  endpoint o servicio), Assert (código HTTP + cuerpo + estado en BD).
- Para reglas de negocio, prueba el servicio directamente (unitaria) Y el endpoint (integración).
- Permisos: usa @pytest.mark.parametrize("rol,esperado", [("admin",201),("consulta",403)...]),
  tomando los casos de la matriz de permisos de specs/api.md (AC-05).
- IA: mockea el cliente del LLM (monkeypatch) y verifica que se llamaron las herramientas MCP
  correctas; las herramientas MCP se prueban contra la BD de prueba sin LLM.
- Nunca uses la BD de producción ni API keys reales en pruebas.

## Frontend (Vitest + Testing Library)
- Archivo junto al componente: Pagina.test.tsx.
- Mockea la API con vi.mock("../api/...").
- Prueba lo que ve el usuario: textos, botones visibles por rol y mensajes de error.

## Antes de entregar
`pytest -q --cov=app --cov-report=term-missing` (meta: más de 70 % en services/) y `npm test`.