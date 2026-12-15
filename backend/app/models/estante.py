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


class Estante(Base):
    __tablename__ = "estantes"
    __table_args__ = (
        UniqueConstraint("pasillo_id", "codigo", name="ux_estantes_pasillo_codigo"),
        CheckConstraint("largo_m > 0", name="ck_estantes_largo"),
        CheckConstraint("fondo_m > 0", name="ck_estantes_fondo"),
        CheckConstraint("alto_m > 0", name="ck_estantes_alto"),
        Index("ix_estantes_pasillo_id", "pasillo_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pasillo_id: Mapped[int] = mapped_column(Integer, ForeignKey("pasillos.id", ondelete="RESTRICT"))
    codigo: Mapped[str] = mapped_column(String(10))
    largo_m: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    fondo_m: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    alto_m: Mapped[Decimal] = mapped_column(Numeric(6, 2))
