from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
)
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column

from app.core.db import Base

MSG_INMUTABLE = "Los movimientos no se pueden modificar ni eliminar"
TIPOS = ("ENTRADA", "SALIDA", "TRASLADO", "AJUSTE")

# BIGINT en PostgreSQL; INTEGER en SQLite para que la clave primaria autoincremente.
_BigId = BigInteger().with_variant(Integer, "sqlite")


class Movimiento(Base):
    """Historial inmutable (RN-04): solo INSERT. Las correcciones son movimientos AJUSTE."""

    __tablename__ = "movimientos"
    __table_args__ = (
        CheckConstraint("tipo IN ('ENTRADA','SALIDA','TRASLADO','AJUSTE')", name="ck_mov_tipo"),
        CheckConstraint("cantidad > 0", name="ck_mov_cantidad"),
        CheckConstraint(
            "tipo <> 'ENTRADA' OR (origen_nivel_id IS NULL AND destino_nivel_id IS NOT NULL)",
            name="ck_mov_entrada",
        ),
        CheckConstraint(
            "tipo <> 'SALIDA' OR (origen_nivel_id IS NOT NULL AND destino_nivel_id IS NULL)",
            name="ck_mov_salida",
        ),
        CheckConstraint(
            "tipo <> 'TRASLADO' OR (origen_nivel_id IS NOT NULL AND destino_nivel_id IS NOT NULL"
            " AND origen_nivel_id <> destino_nivel_id)",
            name="ck_mov_traslado",
        ),
        CheckConstraint(
            "tipo <> 'AJUSTE' OR (movimiento_ref_id IS NOT NULL"
            " AND motivo IS NOT NULL AND length(trim(motivo)) > 0"
            " AND (origen_nivel_id IS NOT NULL OR destino_nivel_id IS NOT NULL)"
            " AND (origen_nivel_id IS NULL OR destino_nivel_id IS NULL"
            " OR origen_nivel_id <> destino_nivel_id))",
            name="ck_mov_ajuste",
        ),
        CheckConstraint(
            "tipo = 'AJUSTE' OR movimiento_ref_id IS NULL", name="ck_mov_ref_solo_ajuste"
        ),
        UniqueConstraint("movimiento_ref_id", name="ux_mov_movimiento_ref_id"),
        UniqueConstraint("sugerencia_id", name="ux_mov_sugerencia_id"),
    )

    id: Mapped[int] = mapped_column(_BigId, primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10))
    producto_id: Mapped[int] = mapped_column(Integer, ForeignKey("productos.id"))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    origen_nivel_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("niveles.id"))
    destino_nivel_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("niveles.id"))
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))
    fecha: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=lambda: datetime.now(UTC)
    )
    movimiento_ref_id: Mapped[int | None] = mapped_column(_BigId, ForeignKey("movimientos.id"))
    motivo: Mapped[str | None] = mapped_column(Text)
    sugerencia_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("sugerencias_ubicacion.id"),  # RN-07; UNIQUE arriba
    )


Index("ix_mov_fecha", Movimiento.fecha.desc())
Index("ix_mov_producto_fecha", Movimiento.producto_id, Movimiento.fecha.desc())
Index("ix_mov_usuario_fecha", Movimiento.usuario_id, Movimiento.fecha.desc())
Index("ix_mov_origen_fecha", Movimiento.origen_nivel_id, Movimiento.fecha.desc())
Index("ix_mov_destino_fecha", Movimiento.destino_nivel_id, Movimiento.fecha.desc())
Index("ix_mov_tipo_fecha", Movimiento.tipo, Movimiento.fecha.desc())


@event.listens_for(Movimiento, "before_update")
@event.listens_for(Movimiento, "before_delete")
def _rechazar_cambios(_mapper: Mapper[Any], _conexion: Connection, _destino: Movimiento) -> None:
    """RN-04: protege contra código propio que intente editar o borrar (cubre SQLite)."""
    raise RuntimeError(MSG_INMUTABLE)
