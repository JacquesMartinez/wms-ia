from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES, Usuario
from app.schemas.ia import ChatIn, ChatOut, ConfirmarIn, SugerenciaIn, SugerenciaOut
from app.schemas.movimientos import MovimientoOut
from app.services import asistente_ia, sugerencia_service

TODOS = Depends(require_roles(*ROLES))
ESCRIBIR = require_roles("admin", "supervisor", "operario")  # consulta -> 403 (P-07 c, RN-08)

router = APIRouter(prefix="/ia", tags=["ia"])


@router.post("/chat", response_model=ChatOut)
def chat(
    datos: ChatIn,
    usuario: Usuario = TODOS,
    db: Session = Depends(get_db),
) -> ChatOut:
    """Pregunta en lenguaje natural; todos los roles (consulta incluido, P-05, AC-41)."""
    return asistente_ia.chat(db, usuario, datos)


@router.post("/sugerir-ubicacion", response_model=SugerenciaOut, status_code=201)
def sugerir_ubicacion(
    datos: SugerenciaIn,
    usuario: Usuario = Depends(ESCRIBIR),
    db: Session = Depends(get_db),
) -> SugerenciaOut:
    """Propone hasta 3 niveles; no mueve nada (RN-07, AC-34, AC-35, AC-37)."""
    return sugerencia_service.sugerir(db, usuario, datos)


@router.get("/sugerencias/{sugerencia_id}", response_model=SugerenciaOut)
def ver_sugerencia(
    sugerencia_id: int,
    _: Usuario = TODOS,
    db: Session = Depends(get_db),
) -> SugerenciaOut:
    return sugerencia_service.obtener(db, sugerencia_id)


@router.post(
    "/sugerencias/{sugerencia_id}/confirmar", response_model=MovimientoOut, status_code=201
)
def confirmar_sugerencia(
    sugerencia_id: int,
    datos: ConfirmarIn,
    usuario: Usuario = Depends(ESCRIBIR),
    db: Session = Depends(get_db),
) -> MovimientoOut:
    """Crea el movimiento a nombre de quien confirma (AC-36)."""
    return sugerencia_service.confirmar(db, sugerencia_id, datos.nivel_id, usuario)


@router.post("/sugerencias/{sugerencia_id}/ignorar", response_model=SugerenciaOut)
def ignorar_sugerencia(
    sugerencia_id: int,
    usuario: Usuario = Depends(ESCRIBIR),
    db: Session = Depends(get_db),
) -> SugerenciaOut:
    return sugerencia_service.ignorar(db, sugerencia_id, usuario)
