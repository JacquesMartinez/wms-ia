from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import Usuario
from app.schemas.auth import UsuarioOut
from app.schemas.comun import Pagina
from app.schemas.usuarios import Rol, UsuarioCreate, UsuarioUpdate
from app.services import usuarios_service

router = APIRouter(
    prefix="/usuarios", tags=["usuarios"], dependencies=[Depends(require_roles("admin"))]
)


@router.get("", response_model=Pagina[UsuarioOut])
def listar(
    rol: Rol | None = None,
    activo: bool | None = None,
    pagina: int = Query(1, ge=1),
    tamano: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Pagina[UsuarioOut]:
    return usuarios_service.listar(db, rol, activo, pagina, tamano)


@router.post("", response_model=UsuarioOut, status_code=201)
def crear(datos: UsuarioCreate, db: Session = Depends(get_db)) -> Usuario:
    return usuarios_service.crear(db, datos)


@router.get("/{usuario_id}", response_model=UsuarioOut)
def obtener(usuario_id: int, db: Session = Depends(get_db)) -> Usuario:
    return usuarios_service.obtener(db, usuario_id)


@router.patch("/{usuario_id}", response_model=UsuarioOut)
def actualizar(usuario_id: int, datos: UsuarioUpdate, db: Session = Depends(get_db)) -> Usuario:
    return usuarios_service.actualizar(db, usuario_id, datos)
