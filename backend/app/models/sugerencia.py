from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

ESTADOS_SUGERENCIA = ("pendiente", "confirmada", "ignorada")
FUENTES = ("llm", "determinista")


class SugerenciaUbicacion(Base):
    """Propuesta de la IA (RN-07): no toca inventario; el movimiento nace al confirmar."""

    __tablename__ = "sugerencias_ubicacion"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="ck_sug_cantidad"),
        CheckConstraint("estado IN ('pendiente','confirmada','ignorada')", name="ck_sug_estado"),
        CheckConstraint("fuente IN ('llm','determinista')", name="ck_sug_fuente"),
        CheckConstraint(
            "estado <> 'confirmada' OR (nivel_confirmado_id IS NOT NULL"
            " AND confirmada_por IS NOT NULL AND resuelta_en IS NOT NULL)",
            name="ck_sug_confirmada",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    producto_id: Mapped[int] = mapped_column(Integer, ForeignKey("productos.id"))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    origen_nivel_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("niveles.id"))
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))
    estado: Mapped[str] = mapped_column(String(12), server_default="pendiente", default="pendiente")
    propuestas: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql")
    )
    fuente: Mapped[str] = mapped_column(String(12))
    nivel_confirmado_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("niveles.id"))
    confirmada_por: Mapped[int | None] = mapped_column(Integer, ForeignKey("usuarios.id"))
    ia_consulta_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("ia_consultas.id"))
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=lambda: datetime.now(UTC)
    )
    resuelta_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index("ix_sug_usuario_creado", SugerenciaUbicacion.usuario_id, SugerenciaUbicacion.creado_en.desc())
Index("ix_sug_estado", SugerenciaUbicacion.estado)
