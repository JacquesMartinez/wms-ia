from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

ESTADOS_LAYOUT = ("borrador", "publicado", "archivado")
ORIGENES_LAYOUT = ("ia", "determinista", "manual")
_JSON = JSON().with_variant(JSONB(), "postgresql")


class Modelo3D(Base):
    """Layout 3D versionado (RN-09): como máximo un publicado y un borrador."""

    __tablename__ = "modelos_3d"
    __table_args__ = (
        UniqueConstraint("version", name="ux_modelos_3d_version"),
        CheckConstraint("estado IN ('borrador','publicado','archivado')", name="ck_m3d_estado"),
        CheckConstraint("origen IN ('ia','determinista','manual')", name="ck_m3d_origen"),
        CheckConstraint("estado <> 'publicado' OR valido", name="ck_m3d_publicado_valido"),
        CheckConstraint(
            "estado = 'borrador' OR (publicado_por IS NOT NULL AND publicado_en IS NOT NULL)",
            name="ck_m3d_datos_publicacion",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(10), server_default="borrador", default="borrador")
    layout: Mapped[dict[str, Any]] = mapped_column(_JSON)
    valido: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False)
    errores: Mapped[list[dict[str, Any]]] = mapped_column(_JSON, server_default="[]", default=list)
    advertencias: Mapped[list[dict[str, Any]]] = mapped_column(
        _JSON, server_default="[]", default=list
    )
    origen: Mapped[str] = mapped_column(String(12))
    estructura_hash: Mapped[str] = mapped_column(String(64))
    ia_consulta_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("ia_consultas.id"))
    creado_por: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"))
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=lambda: datetime.now(UTC)
    )
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    publicado_por: Mapped[int | None] = mapped_column(Integer, ForeignKey("usuarios.id"))
    publicado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index(
    "ux_modelos_3d_un_publicado",
    Modelo3D.estado,
    unique=True,
    postgresql_where=text("estado = 'publicado'"),
    sqlite_where=text("estado = 'publicado'"),
)
Index(
    "ux_modelos_3d_un_borrador",
    Modelo3D.estado,
    unique=True,
    postgresql_where=text("estado = 'borrador'"),
    sqlite_where=text("estado = 'borrador'"),
)
