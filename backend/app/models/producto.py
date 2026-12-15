from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Producto(Base):
    """Producto del catalogo (CRUD en `producto_service`)."""

    __tablename__ = "productos"
    __table_args__ = (
        CheckConstraint("largo_m > 0", name="ck_productos_largo"),
        CheckConstraint("ancho_m > 0", name="ck_productos_ancho"),
        CheckConstraint("alto_m > 0", name="ck_productos_alto"),
        CheckConstraint("peso_kg > 0", name="ck_productos_peso"),
        CheckConstraint("stock_minimo >= 0", name="ck_productos_stock_minimo"),
        Index("ux_productos_sku", "sku", unique=True),
        Index("ix_productos_categoria", "categoria"),
        # AC-29: ILIKE '%texto%' en PostgreSQL (pg_trgm); en SQLite queda un indice comun.
        Index(
            "ix_productos_nombre_trgm",
            "nombre",
            postgresql_using="gin",
            postgresql_ops={"nombre": "gin_trgm_ops"},
        ),
        Index(
            "ix_productos_sku_trgm",
            "sku",
            postgresql_using="gin",
            postgresql_ops={"sku": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(40))
    nombre: Mapped[str] = mapped_column(String(150))
    categoria: Mapped[str] = mapped_column(String(60))
    unidad_medida: Mapped[str] = mapped_column(
        String(20), server_default="unidad", default="unidad"
    )
    largo_m: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    ancho_m: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    alto_m: Mapped[Decimal] = mapped_column(Numeric(8, 4))
    volumen_m3: Mapped[Decimal] = mapped_column(
        Numeric(14, 6), Computed("largo_m * ancho_m * alto_m", persisted=True)
    )
    peso_kg: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    stock_minimo: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), server_default="0", default=Decimal(0)
    )
    permite_decimales: Mapped[bool] = mapped_column(Boolean, server_default=false(), default=False)
    activo: Mapped[bool] = mapped_column(Boolean, server_default=true(), default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
