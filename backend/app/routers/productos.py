from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES
from app.schemas.comun import Pagina
from app.schemas.productos import ProductoCreate, ProductoOut, ProductoUpdate
from app.services import producto_service as svc

LEER = Depends(require_roles(*ROLES))
ESCRIBIR = Depends(require_roles("admin", "supervisor"))

router = APIRouter(prefix="/productos", tags=["productos"])


@router.get("", response_model=Pagina[ProductoOut], dependencies=[LEER])
def listar(
    q: str | None = None,
    categoria: str | None = None,
    bajo_minimo: bool | None = None,
    activo: bool | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    tamano: Annotated[int, Query(ge=1, le=200)] = 50,
    db: Session = Depends(get_db),
) -> Pagina[ProductoOut]:
    return svc.listar(
        db,
        q=q,
        categoria=categoria,
        bajo_minimo=bajo_minimo,
        activo=activo,
        pagina=pagina,
        tamano=tamano,
    )


@router.post("", response_model=ProductoOut, status_code=201, dependencies=[ESCRIBIR])
def crear(datos: ProductoCreate, db: Session = Depends(get_db)) -> ProductoOut:
    return svc.crear(db, datos)


@router.get("/categorias", response_model=list[str], dependencies=[LEER])
def categorias(db: Session = Depends(get_db)) -> list[str]:
    return svc.categorias(db)


@router.get("/sku/{sku}", response_model=ProductoOut, dependencies=[LEER])
def por_sku(sku: str, db: Session = Depends(get_db)) -> ProductoOut:
    return svc.obtener_por_sku(db, sku)


@router.get("/{producto_id}", response_model=ProductoOut, dependencies=[LEER])
def detalle(producto_id: int, db: Session = Depends(get_db)) -> ProductoOut:
    return svc.obtener(db, producto_id)


@router.patch("/{producto_id}", response_model=ProductoOut, dependencies=[ESCRIBIR])
def actualizar(
    producto_id: int, datos: ProductoUpdate, db: Session = Depends(get_db)
) -> ProductoOut:
    return svc.actualizar(db, producto_id, datos)


@router.delete("/{producto_id}", status_code=204, dependencies=[ESCRIBIR])
def desactivar(producto_id: int, db: Session = Depends(get_db)) -> None:
    svc.desactivar(db, producto_id)
