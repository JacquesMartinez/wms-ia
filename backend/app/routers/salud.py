from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.salud import SaludOut
from app.services.salud import estado_salud

router = APIRouter(tags=["salud"])


@router.get("/salud", response_model=SaludOut)
def salud(response: Response, db: Annotated[Session, Depends(get_db)]) -> SaludOut:
    """Healthcheck de Easypanel: 200 si la BD responde, 503 si no."""
    resultado = estado_salud(db)
    if resultado.bd != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return resultado
