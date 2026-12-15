from pydantic import BaseModel


class Pagina[T](BaseModel):
    """Respuesta paginada genérica: {items, total, pagina, tamano}."""

    items: list[T]
    total: int
    pagina: int
    tamano: int
