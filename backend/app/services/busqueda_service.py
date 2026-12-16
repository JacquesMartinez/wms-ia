"""Búsqueda de productos con existencias para el visor 3D (AC-44, AC-74)."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.modelo3d import Modelo3D
from app.models.nivel import Nivel
from app.schemas.ruta import BusquedaOut, NivelBuscado
from app.services import stock_service

LIMITE = 20


def _niveles_en_layout(db: Session) -> set[int]:
    datos: dict[str, Any] | None = db.scalar(
        select(Modelo3D.layout).where(Modelo3D.estado == "publicado")
    )
    if datos is None:
        return set()
    return {n["nivel_id"] for e in datos.get("estantes", []) for n in e.get("niveles", [])}


def buscar(db: Session, q: str) -> list[BusquedaOut]:
    """Productos activos por SKU o nombre que tienen stock, con los niveles donde está.

    Sin stock no aparece (AC-44): `[]` significa "no está en el almacén". No depende del layout:
    el 3D decide qué dibujar; `en_layout` avisa de los niveles que el layout publicado no incluye.
    """
    encontrados = stock_service.buscar(db, q, LIMITE, solo_con_stock=True)
    niveles = {u.nivel_id for r in encontrados for u in r.ubicaciones}
    estantes = (
        dict(db.execute(select(Nivel.id, Nivel.estante_id).where(Nivel.id.in_(niveles))).all())
        if niveles
        else {}
    )
    en_layout = _niveles_en_layout(db) if niveles else set()
    return [
        BusquedaOut(
            producto=r.producto,
            niveles=[
                NivelBuscado(
                    nivel_id=u.nivel_id,
                    estante_id=estantes[u.nivel_id],
                    ruta=u.ruta,
                    cantidad=u.cantidad,
                    en_layout=u.nivel_id in en_layout,
                )
                for u in r.ubicaciones
            ],
        )
        for r in encontrados
    ]
