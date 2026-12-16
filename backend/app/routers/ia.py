from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import require_roles
from app.models.usuario import ROLES, Usuario
from app.schemas.ia import ChatIn, ChatOut
from app.services import asistente_ia

TODOS = Depends(require_roles(*ROLES))

router = APIRouter(prefix="/ia", tags=["ia"])


@router.post("/chat", response_model=ChatOut)
def chat(
    datos: ChatIn,
    usuario: Usuario = TODOS,
    db: Session = Depends(get_db),
) -> ChatOut:
    """Pregunta en lenguaje natural; todos los roles (consulta incluido, P-05, AC-41)."""
    return asistente_ia.chat(db, usuario, datos)
