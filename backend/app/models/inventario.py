from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Inventario(Base):
    """Saldo por (producto, nivel). Solo lo modificará `movimiento_service` (PR de movimientos)."""

    __tablename__ = "inventario"
    __table_args__ = (
        CheckConstraint("cantidad >= 0", name="ck_inventario_cantidad"),
        Index("ix_inventario_nivel_id", "nivel_id"),
    )

    producto_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("productos.id", ondelete="RESTRICT"), primary_key=True
    )
    nivel_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("niveles.id", ondelete="RESTRICT"), primary_key=True
    )
    cantidad: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), server_default="0", default=Decimal(0)
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
