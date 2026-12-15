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
   `HTTPException(status_code=409, detail="Stock insuficiente en la ubicación de origen")`.
5. Router delgado en app/routers/<entidad>.py:
   @router.post("/", response_model=ProductoOut, status_code=201)
   def crear(data: ProductoCreate, db: Session = Depends(get_db),
             user = Depends(require_roles("admin", "supervisor"))):
       return producto_service.crear(db, data, user)
6. Registra el router en app/main.py con prefijo /api/v1/<entidad>.
7. Pruebas en tests/test_<entidad>.py (sigue la skill escribir-pruebas): caso feliz,
   validación 422, regla de negocio 409 y rol sin permiso 403.
8. `pytest -q`; actualiza specs/api.md si cambió algo.

Códigos: 200 OK, 201 creado, 401 sin token, 403 rol sin permiso, 404 no existe,
409 viola regla de negocio, 422 datos inválidos.