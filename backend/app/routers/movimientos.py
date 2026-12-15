from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES, Usuario
from app.schemas.comun import Pagina
from app.schemas.movimientos import AjusteCreate, MovimientoCreate, MovimientoOut, TipoMovimiento
from app.services import movimiento_service as svc

ESCRIBIR = require_roles("admin", "supervisor", "operario")
CORREGIR = require_roles("admin", "supervisor")
LEER = Depends(require_roles(*ROLES))

# No hay PUT/PATCH/DELETE: el enrutador responde 405 antes de ejecutar dependencias (RN-04, P-06).
router = APIRouter(prefix="/movimientos", tags=["movimientos"])


@router.post("", response_model=MovimientoOut, status_code=201)
def registrar(
    datos: MovimientoCreate,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(ESCRIBIR),
) -> MovimientoOut:
    return svc.registrar(db, datos, usuario)


@router.post("/ajustes", response_model=MovimientoOut, status_code=201)
def ajustar(
    datos: AjusteCreate,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(CORREGIR),
) -> MovimientoOut:
    return svc.ajustar(db, datos, usuario)


@router.get("", response_model=Pagina[MovimientoOut], dependencies=[LEER])
def listar(
    producto_id: int | None = None,
    nivel_id: int | None = None,
    zona_id: int | None = None,
    usuario_id: int | None = None,
    tipo: TipoMovimiento | None = None,
    desde: datetime | None = None,
    hasta: datetime | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    tamano: Annotated[int, Query(ge=1, le=200)] = 50,
    db: Session = Depends(get_db),
) -> Pagina[MovimientoOut]:
    return svc.listar(
        db,
        producto_id=producto_id,
        nivel_id=nivel_id,
        zona_id=zona_id,
        usuario_id=usuario_id,
        tipo=tipo,
        desde=desde,
        hasta=hasta,
        pagina=pagina,
        tamano=tamano,
    )


@router.get("/{movimiento_id}", response_model=MovimientoOut, dependencies=[LEER])
def obtener(movimiento_id: int, db: Session = Depends(get_db)) -> MovimientoOut:
    return svc.obtener(db, movimiento_id)
