from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.salud import SaludOut


def estado_salud(db: Session) -> SaludOut:
    """Comprueba la conexión a la BD sin exponer secretos."""
    try:
        db.execute(text("SELECT 1"))
        bd = "ok"
    except SQLAlchemyError:
        bd = "error"
    return SaludOut(
        estado="ok" if bd == "ok" else "degradado",
        bd=bd,
        llm_proveedor=get_settings().llm_provider,
    )
