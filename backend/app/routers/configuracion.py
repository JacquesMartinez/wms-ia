from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.configuracion import Configuracion
from app.models.usuario import Usuario
from app.schemas.configuracion import ConfiguracionOut, ConfiguracionUpdate
from app.services import configuracion_service

SOLO_ADMIN = require_roles("admin")
router = APIRouter(prefix="/configuracion", tags=["configuración"])


@router.get("", response_model=ConfiguracionOut, dependencies=[Depends(SOLO_ADMIN)])
def obtener(db: Session = Depends(get_db)) -> Configuracion:
    return configuracion_service.obtener_configuracion(db)


@router.put("", response_model=ConfiguracionOut)
def actualizar(
    datos: ConfiguracionUpdate,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(SOLO_ADMIN),
) -> Configuracion:
    return configuracion_service.actualizar(db, datos, usuario)
