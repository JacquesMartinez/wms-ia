from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES
from app.schemas.comun import Pagina
from app.schemas.stock import StockOut, StockProductoOut
from app.services import stock_service as svc

LEER = Depends(require_roles(*ROLES))

router = APIRouter(prefix="/stock", tags=["stock"], dependencies=[LEER])


@router.get("", response_model=Pagina[StockOut])
def listar(
    producto_id: int | None = None,
    nivel_id: int | None = None,
    zona_id: int | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    tamano: Annotated[int, Query(ge=1, le=200)] = 50,
    db: Session = Depends(get_db),
) -> Pagina[StockOut]:
    return svc.listar(
        db,
        producto_id=producto_id,
        nivel_id=nivel_id,
        zona_id=zona_id,
        pagina=pagina,
        tamano=tamano,
    )


@router.get("/buscar", response_model=list[StockProductoOut])
def buscar(
    q: Annotated[str, Query()],
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    db: Session = Depends(get_db),
) -> list[StockProductoOut]:
    q = q.strip()
    if len(q) < 2:
        raise HTTPException(status_code=422, detail="La búsqueda requiere al menos 2 caracteres")
    return svc.buscar(db, q, limite)


@router.get("/productos/{producto_id}", response_model=StockProductoOut)
def stock_producto(producto_id: int, db: Session = Depends(get_db)) -> StockProductoOut:
    return svc.stock_producto(db, producto_id)
