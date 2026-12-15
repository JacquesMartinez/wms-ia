from fastapi import APIRouter

router = APIRouter(tags=["salud"])


@router.get("/health")
def health() -> dict[str, str]:
    """Comprobación mínima de que la API está viva (no consulta la BD); ver también /salud."""
    return {"status": "ok"}
