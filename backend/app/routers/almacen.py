from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES, Usuario
from app.schemas.almacen import AlmacenOut, AlmacenUpdate
from app.services import almacen_service

SOLO_ADMIN = require_roles("admin")
router = APIRouter(prefix="/almacen", tags=["almacén"])


@router.get("", response_model=AlmacenOut, dependencies=[Depends(require_roles(*ROLES))])
def obtener(db: Session = Depends(get_db)) -> AlmacenOut:
    return almacen_service.obtener(db)


@router.put("", response_model=AlmacenOut)
def actualizar(
    datos: AlmacenUpdate,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(SOLO_ADMIN),
) -> AlmacenOut:
    return almacen_service.actualizar(db, datos, usuario)
