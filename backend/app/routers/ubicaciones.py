from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.estante import Estante
from app.models.pasillo import Pasillo
from app.models.usuario import ROLES
from app.models.zona import Zona
from app.schemas.ubicaciones import (
    EstanteCreate,
    EstanteOut,
    EstanteUpdate,
    NivelCreate,
    NivelDetalle,
    NivelOut,
    NivelUpdate,
    PasilloCreate,
    PasilloOut,
    PasilloUpdate,
    ZonaArbol,
    ZonaCreate,
    ZonaOut,
    ZonaUpdate,
)
from app.services import ubicacion_service as svc

LEER = Depends(require_roles(*ROLES))
ESCRIBIR = Depends(require_roles("admin"))

router = APIRouter(prefix="/ubicaciones", tags=["ubicaciones"])


@router.get("/arbol", response_model=list[ZonaArbol], dependencies=[LEER])
def arbol(db: Session = Depends(get_db)) -> list[ZonaArbol]:
    return svc.arbol(db)


# --- Zonas ---
@router.get("/zonas", response_model=list[ZonaOut], dependencies=[LEER])
def listar_zonas(db: Session = Depends(get_db)) -> list[Zona]:
    return svc.listar_zonas(db)


@router.post("/zonas", response_model=ZonaOut, status_code=201, dependencies=[ESCRIBIR])
def crear_zona(datos: ZonaCreate, db: Session = Depends(get_db)) -> Zona:
    return svc.crear_zona(db, datos)


@router.patch("/zonas/{zona_id}", response_model=ZonaOut, dependencies=[ESCRIBIR])
def actualizar_zona(zona_id: int, datos: ZonaUpdate, db: Session = Depends(get_db)) -> Zona:
    return svc.actualizar_zona(db, zona_id, datos)


@router.delete("/zonas/{zona_id}", status_code=204, dependencies=[ESCRIBIR])
def eliminar_zona(zona_id: int, db: Session = Depends(get_db)) -> None:
    svc.eliminar_zona(db, zona_id)


# --- Pasillos ---
@router.get("/pasillos", response_model=list[PasilloOut], dependencies=[LEER])
def listar_pasillos(zona_id: int | None = None, db: Session = Depends(get_db)) -> list[Pasillo]:
    return svc.listar_pasillos(db, zona_id)


@router.post("/pasillos", response_model=PasilloOut, status_code=201, dependencies=[ESCRIBIR])
def crear_pasillo(datos: PasilloCreate, db: Session = Depends(get_db)) -> Pasillo:
    return svc.crear_pasillo(db, datos)


@router.patch("/pasillos/{pasillo_id}", response_model=PasilloOut, dependencies=[ESCRIBIR])
def actualizar_pasillo(
    pasillo_id: int, datos: PasilloUpdate, db: Session = Depends(get_db)
) -> Pasillo:
    return svc.actualizar_pasillo(db, pasillo_id, datos)


@router.delete("/pasillos/{pasillo_id}", status_code=204, dependencies=[ESCRIBIR])
def eliminar_pasillo(pasillo_id: int, db: Session = Depends(get_db)) -> None:
    svc.eliminar_pasillo(db, pasillo_id)


# --- Estantes ---
@router.get("/estantes", response_model=list[EstanteOut], dependencies=[LEER])
def listar_estantes(pasillo_id: int | None = None, db: Session = Depends(get_db)) -> list[Estante]:
    return svc.listar_estantes(db, pasillo_id)


@router.post("/estantes", response_model=EstanteOut, status_code=201, dependencies=[ESCRIBIR])
def crear_estante(datos: EstanteCreate, db: Session = Depends(get_db)) -> Estante:
    return svc.crear_estante(db, datos)


@router.patch("/estantes/{estante_id}", response_model=EstanteOut, dependencies=[ESCRIBIR])
def actualizar_estante(
    estante_id: int, datos: EstanteUpdate, db: Session = Depends(get_db)
) -> Estante:
    return svc.actualizar_estante(db, estante_id, datos)


@router.delete("/estantes/{estante_id}", status_code=204, dependencies=[ESCRIBIR])
def eliminar_estante(estante_id: int, db: Session = Depends(get_db)) -> None:
    svc.eliminar_estante(db, estante_id)


# --- Niveles ---
@router.get("/niveles", response_model=list[NivelOut], dependencies=[LEER])
def listar_niveles(estante_id: int | None = None, db: Session = Depends(get_db)) -> list[NivelOut]:
    return svc.listar_niveles(db, estante_id)


@router.post("/niveles", response_model=NivelOut, status_code=201, dependencies=[ESCRIBIR])
def crear_nivel(datos: NivelCreate, db: Session = Depends(get_db)) -> NivelOut:
    return svc.crear_nivel(db, datos)


@router.get("/niveles/{nivel_id}", response_model=NivelDetalle, dependencies=[LEER])
def detalle_nivel(nivel_id: int, db: Session = Depends(get_db)) -> NivelDetalle:
    return svc.detalle_nivel(db, nivel_id)


@router.patch("/niveles/{nivel_id}", response_model=NivelOut, dependencies=[ESCRIBIR])
def actualizar_nivel(nivel_id: int, datos: NivelUpdate, db: Session = Depends(get_db)) -> NivelOut:
    return svc.actualizar_nivel(db, nivel_id, datos)


@router.delete("/niveles/{nivel_id}", status_code=204, dependencies=[ESCRIBIR])
def eliminar_nivel(nivel_id: int, db: Session = Depends(get_db)) -> None:
    svc.eliminar_nivel(db, nivel_id)
