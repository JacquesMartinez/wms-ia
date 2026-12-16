"""Búsqueda de productos y ruta más corta para el visor 3D (PR 15)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES
from app.schemas.ruta import BusquedaOut, RutaOut
from app.services import busqueda_service, ruta_service

router = APIRouter(
    prefix="/almacen", tags=["almacén 3D"], dependencies=[Depends(require_roles(*ROLES))]
)


@router.get("/buscar", response_model=list[BusquedaOut])
def buscar(q: Annotated[str, Query()], db: Session = Depends(get_db)) -> list[BusquedaOut]:
    q = q.strip()
    if len(q) < 2:
        raise HTTPException(status_code=422, detail="La búsqueda requiere al menos 2 caracteres")
    return busqueda_service.buscar(db, q)


@router.get("/ruta", response_model=RutaOut)
def ruta(
    nivel_id: Annotated[int, Query(ge=1)],
    desde_nivel_id: Annotated[int | None, Query(ge=1)] = None,
    db: Session = Depends(get_db),
) -> RutaOut:
    return ruta_service.calcular_ruta(db, nivel_id, desde_nivel_id)
