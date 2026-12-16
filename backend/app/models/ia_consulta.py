from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

TIPOS_IA = ("chat", "sugerencia", "layout")
ESTADOS_IA = ("ok", "error", "fallback")


class IaConsulta(Base):
    """Auditoría de cada llamada a la IA (P-05). La escribe el sistema, nunca el usuario."""

    __tablename__ = "ia_consultas"
    __table_args__ = (
        CheckConstraint("tipo IN ('chat','sugerencia','layout')", name="ck_iac_tipo"),
        CheckConstraint("estado IN ('ok','error','fallback')", name="ck_iac_estado"),
        CheckConstraint(
            "resultado_sugerencia IS NULL OR resultado_sugerencia IN "
            "('pendiente','aceptada','ignorada')",
            name="ck_iac_resultado",
        ),
        CheckConstraint(
            "(tipo = 'sugerencia' AND resultado_sugerencia IS NOT NULL)"
            " OR (tipo <> 'sugerencia' AND resultado_sugerencia IS NULL)",
            name="ck_iac_resultado_sugerencia",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))
    tipo: Mapped[str] = mapped_column(String(12))
    pregunta: Mapped[str] = mapped_column(Text)
    respuesta: Mapped[str | None] = mapped_column(Text)
    herramientas: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), server_default="[]", default=list
    )
    proveedor: Mapped[str] = mapped_column(String(20))
    modelo: Mapped[str | None] = mapped_column(String(100))
    estado: Mapped[str] = mapped_column(String(10))
    resultado_sugerencia: Mapped[str | None] = mapped_column(String(10))
    error: Mapped[str | None] = mapped_column(Text)
    duracion_ms: Mapped[int | None] = mapped_column(Integer)
    tokens_entrada: Mapped[int | None] = mapped_column(Integer)
    tokens_salida: Mapped[int | None] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=lambda: datetime.now(UTC)
    )


Index("ix_iac_usuario_creado", IaConsulta.usuario_id, IaConsulta.creado_en.desc())
Index("ix_iac_tipo_creado", IaConsulta.tipo, IaConsulta.creado_en.desc())
