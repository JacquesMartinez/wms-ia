from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errores import registrar_manejadores
from app.deps import bloquear_escritura_consulta
from app.routers import (
    almacen,
    almacen3d,
    almacen_busqueda,
    almacen_vivo,
    auth,
    configuracion,
    dashboard,
    health,
    ia,
    movimientos,
    productos,
    reportes,
    salud,
    stock,
    ubicaciones,
    usuarios,
)

api_v1 = APIRouter(prefix="/api/v1", dependencies=[Depends(bloquear_escritura_consulta)])
api_v1.include_router(health.router)
api_v1.include_router(salud.router)
api_v1.include_router(auth.router)
api_v1.include_router(usuarios.router)
api_v1.include_router(almacen.router)
api_v1.include_router(almacen3d.router)
api_v1.include_router(almacen_vivo.router)
api_v1.include_router(almacen_busqueda.router)
api_v1.include_router(ubicaciones.router)
api_v1.include_router(configuracion.router)
api_v1.include_router(productos.router)
api_v1.include_router(stock.router)
api_v1.include_router(movimientos.router)
api_v1.include_router(dashboard.router)
api_v1.include_router(reportes.router)
api_v1.include_router(ia.router)


def create_app() -> FastAPI:
    app = FastAPI(title="WMS IA", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins_lista,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition", "X-Tiempo-Generacion-Ms"],
    )
    registrar_manejadores(app)
    app.include_router(api_v1)
    return app


app = create_app()
