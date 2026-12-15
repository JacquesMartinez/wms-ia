from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.usuario import Usuario


class Configuracion(Base):
    """Parámetros del sistema, una sola fila (id = 1, P-20)."""

    __tablename__ = "configuracion"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_configuracion_una_fila"),
        CheckConstraint("factor_reposicion >= 1", name="ck_configuracion_factor"),
        CheckConstraint("ancho_min_pasillo_m > 0", name="ck_configuracion_ancho_pasillo"),
        CheckConstraint("ventana_rotacion_dias BETWEEN 1 AND 365", name="ck_configuracion_ventana"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False, default=1)
    factor_reposicion: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), server_default="2", default=Decimal(2)
    )
    ancho_min_pasillo_m: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), server_default="2.50", default=Decimal("2.5")
    )
    ventana_rotacion_dias: Mapped[int] = mapped_column(
        SmallInteger, server_default="30", default=30
    )
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actualizado_por: Mapped[int | None] = mapped_column(Integer, ForeignKey("usuarios.id"))

    actualizador: Mapped[Usuario | None] = relationship()
