from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Pasillo(Base):
    __tablename__ = "pasillos"
    __table_args__ = (
        UniqueConstraint("zona_id", "codigo", name="ux_pasillos_zona_codigo"),
        CheckConstraint("ancho_m > 0", name="ck_pasillos_ancho"),
        Index("ix_pasillos_zona_id", "zona_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    zona_id: Mapped[int] = mapped_column(Integer, ForeignKey("zonas.id", ondelete="RESTRICT"))
    codigo: Mapped[str] = mapped_column(String(10))
    ancho_m: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), server_default="3.00", default=Decimal("3.00")
    )
