---
name: crear-endpoint-fastapi
description: Procedimiento para crear un endpoint nuevo en el backend FastAPI del WMS (modelo, schema, servicio, router, permisos y prueba). Úsalo siempre que se agregue o modifique un endpoint.
---
# Crear un endpoint FastAPI en WMS IA

1. Verifica que el endpoint está en specs/api.md (método, ruta, rol, request, response).
   Si no está, detente y pide al arquitecto que lo agregue.
2. Modelo (si hace falta) en app/models/<entidad>.py con SQLAlchemy 2:
   `class Producto(Base): __tablename__ = "productos"; id: Mapped[int] = mapped_column(primary_key=True)`
   Luego: `alembic revision --autogenerate -m "<cambio>"` y revisa la migración generada.
3. Schemas Pydantic en app/schemas/<entidad>.py: <Entidad>Create, <Entidad>Update, <Entidad>Out
   (con `model_config = ConfigDict(from_attributes=True)`).
4. Lógica en app/services/<entidad>_service.py. Aquí van las reglas de negocio; lanza
   `HTTPException(status_code=400, detail="Stock insuficiente en la ubicación de origen: disponible 5, solicitado 6")`.
   Usa el mensaje exacto de specs/business-rules.md. 409 solo para conflictos de estado o unicidad
   (p. ej. `HTTPException(status_code=409, detail="Ya existe un producto con el SKU FIL-001")`).
5. Router delgado en app/routers/<entidad>.py:
   @router.post("/", response_model=ProductoOut, status_code=201)
   def crear(data: ProductoCreate, db: Session = Depends(get_db),
             user = Depends(require_roles("admin", "supervisor"))):
       return producto_service.crear(db, data, user)
6. Registra el router en app/main.py con prefijo /api/v1/<entidad>.
7. Pruebas en tests/test_<entidad>.py (sigue la skill escribir-pruebas): caso feliz,
   validación 422, regla de negocio 400 (o conflicto 409 si aplica) y rol sin permiso 403.
8. `pytest -q`; actualiza specs/api.md si cambió algo.

Códigos (decisión del director P-01/P-06, 2026-12-14; detalle en specs/api.md):
200 OK, 201 creado, 204 sin contenido, 401 sin token o token vencido, 403 rol sin permiso,
404 no existe,
400 viola una regla de negocio de inventario (RN-01 stock negativo, RN-03 capacidad, AJUSTE inválido),
405 método no permitido: PUT/PATCH/DELETE de movimientos para TODOS los roles (no definas esas rutas;
    FastAPI responde 405 antes de ejecutar dependencias),
409 SOLO conflicto de estado o unicidad (SKU/usuario duplicado, segundo borrador de layout,
    movimiento ya ajustado, sugerencia ya resuelta, cambio que dejaría un nivel sobre su capacidad),
422 datos inválidos (Pydantic) o layout inválido (RN-10).
Cantidades: `Decimal` (NUMERIC(14,3)), nunca float; si el producto tiene `permite_decimales=False`
y llega una cantidad con decimales -> 422 "Este producto solo admite cantidades enteras".