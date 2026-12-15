"""Rutas legibles de los niveles (compartidas por ubicaciones, stock y movimientos)."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.estante import Estante
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.zona import Zona


def rutas_niveles(db: Session, nivel_ids: Iterable[int] | None = None) -> dict[int, str]:
    """`Zona A › Pasillo 1 › Estante E3 › Nivel 2` por nivel, armada por JOIN."""
    consulta = (
        select(Nivel.id, Nivel.numero, Estante.codigo, Pasillo.codigo, Zona.codigo)
        .join(Estante, Estante.id == Nivel.estante_id)
        .join(Pasillo, Pasillo.id == Estante.pasillo_id)
        .join(Zona, Zona.id == Pasillo.zona_id)
    )
    if nivel_ids is not None:
        consulta = consulta.where(Nivel.id.in_(list(nivel_ids)))
    return {
        nid: f"Zona {z} › Pasillo {p} › Estante {e} › Nivel {n}"
        for nid, n, e, p, z in db.execute(consulta)
    }
