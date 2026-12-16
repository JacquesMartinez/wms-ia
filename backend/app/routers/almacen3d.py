from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import get_current_user, require_roles
from app.models.usuario import ROLES, Usuario
from app.schemas.comun import Pagina
from app.schemas.layout import (
    BorradorIn,
    LayoutOut,
    LayoutPublicadoOut,
    LayoutResumen,
    PropuestaIn,
    SincronizacionOut,
)
from app.services import layout_service as svc

_ADMIN = require_roles("admin")
SOLO_ADMIN = Depends(_ADMIN)
MSG_SOLO_ADMIN_PUBLICA = "Solo un administrador puede publicar el layout"

router = APIRouter(prefix="/almacen/layout", tags=["almacén 3D"])


def _admin_publica(usuario: Usuario = Depends(get_current_user)) -> Usuario:
    """RN-09: el 403 de publicar lleva su propio mensaje."""
    if usuario.rol != "admin":
        raise HTTPException(status_code=403, detail=MSG_SOLO_ADMIN_PUBLICA)
    return usuario


@router.get("", response_model=LayoutPublicadoOut, dependencies=[Depends(require_roles(*ROLES))])
def publicado(db: Session = Depends(get_db)) -> LayoutPublicadoOut:
    return svc.obtener_publicado(db)


@router.post("/propuesta", response_model=LayoutOut, status_code=201)
def proponer(
    datos: Annotated[PropuestaIn | None, Body()] = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(_ADMIN),
) -> LayoutOut:
    instrucciones = datos.instrucciones if datos else None
    return LayoutOut.model_validate(svc.proponer(db, usuario, instrucciones))


@router.get("/borrador", response_model=LayoutOut, dependencies=[SOLO_ADMIN])
def ver_borrador(db: Session = Depends(get_db)) -> LayoutOut:
    return LayoutOut.model_validate(svc.obtener_borrador(db))


@router.put("/borrador", response_model=LayoutOut, dependencies=[SOLO_ADMIN])
def editar_borrador(datos: BorradorIn, db: Session = Depends(get_db)) -> LayoutOut:
    return LayoutOut.model_validate(svc.editar_borrador(db, datos))


@router.post("/borrador/publicar", response_model=LayoutOut)
def publicar(
    db: Session = Depends(get_db), usuario: Usuario = Depends(_admin_publica)
) -> LayoutOut:
    return LayoutOut.model_validate(svc.publicar(db, usuario))


@router.delete("/borrador", status_code=204, dependencies=[SOLO_ADMIN])
def descartar_borrador(db: Session = Depends(get_db)) -> Response:
    svc.descartar_borrador(db)
    return Response(status_code=204)


@router.get("/sincronizacion", response_model=SincronizacionOut, dependencies=[SOLO_ADMIN])
def sincronizacion(db: Session = Depends(get_db)) -> SincronizacionOut:
    return svc.sincronizacion(db)


@router.get("/versiones", response_model=Pagina[LayoutResumen], dependencies=[SOLO_ADMIN])
def versiones(
    pagina: Annotated[int, Query(ge=1)] = 1,
    tamano: Annotated[int, Query(ge=1, le=200)] = 50,
    db: Session = Depends(get_db),
) -> Pagina[LayoutResumen]:
    return svc.listar_versiones(db, pagina, tamano)


@router.get("/{layout_id}", response_model=LayoutOut, dependencies=[SOLO_ADMIN])
def version(layout_id: int, db: Session = Depends(get_db)) -> LayoutOut:
    return LayoutOut.model_validate(svc.obtener_version(db, layout_id))
