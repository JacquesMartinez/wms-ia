from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Nivel(Base):
    __tablename__ = "niveles"
    __table_args__ = (
        UniqueConstraint("estante_id", "numero", name="ux_niveles_estante_numero"),
        CheckConstraint("numero >= 1", name="ck_niveles_numero"),
        CheckConstraint("alto_m > 0", name="ck_niveles_alto"),
        CheckConstraint("capacidad_kg > 0", name="ck_niveles_capacidad_kg"),
        CheckConstraint("capacidad_m3 > 0", name="ck_niveles_capacidad_m3"),
        Index("ix_niveles_estante_id", "estante_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    estante_id: Mapped[int] = mapped_column(Integer, ForeignKey("estantes.id", ondelete="RESTRICT"))
    numero: Mapped[int] = mapped_column(SmallInteger)
    alto_m: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    capacidad_kg: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    capacidad_m3: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    activo: Mapped[bool] = mapped_column(Boolean, server_default=true(), default=True)
