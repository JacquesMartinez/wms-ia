from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Almacen(Base):
    """Datos físicos del almacén. Una sola fila (id = 1): alcance de un solo almacén."""

    __tablename__ = "almacen"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_almacen_una_fila"),
        CheckConstraint("largo_m > 0", name="ck_almacen_largo"),
        CheckConstraint("ancho_m > 0", name="ck_almacen_ancho"),
        CheckConstraint("alto_m > 0", name="ck_almacen_alto"),
        CheckConstraint("entrada_x BETWEEN 0 AND largo_m", name="ck_almacen_entrada_x"),
        CheckConstraint("entrada_z BETWEEN 0 AND ancho_m", name="ck_almacen_entrada_z"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False, default=1)
    nombre: Mapped[str] = mapped_column(String(100))
    largo_m: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    ancho_m: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    alto_m: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    entrada_x: Mapped[Decimal] = mapped_column(Numeric(8, 2), server_default="0", default=0)
    entrada_z: Mapped[Decimal] = mapped_column(Numeric(8, 2), server_default="0", default=0)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actualizado_por: Mapped[int | None] = mapped_column(Integer, ForeignKey("usuarios.id"))
