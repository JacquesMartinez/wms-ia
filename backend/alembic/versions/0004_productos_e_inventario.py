"""crear tablas productos e inventario (solo modelo; sin endpoints todavia)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "productos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sku", sa.String(length=40), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("categoria", sa.String(length=60), nullable=False),
        sa.Column("unidad_medida", sa.String(length=20), server_default="unidad", nullable=False),
        sa.Column("largo_m", sa.Numeric(8, 4), nullable=False),
        sa.Column("ancho_m", sa.Numeric(8, 4), nullable=False),
        sa.Column("alto_m", sa.Numeric(8, 4), nullable=False),
        sa.Column(
            "volumen_m3",
            sa.Numeric(14, 6),
            sa.Computed("largo_m * ancho_m * alto_m", persisted=True),
            nullable=False,
        ),
        sa.Column("peso_kg", sa.Numeric(10, 3), nullable=False),
        sa.Column("stock_minimo", sa.Numeric(14, 3), server_default="0", nullable=False),
        sa.Column("permite_decimales", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("activo", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("largo_m > 0", name="ck_productos_largo"),
        sa.CheckConstraint("ancho_m > 0", name="ck_productos_ancho"),
        sa.CheckConstraint("alto_m > 0", name="ck_productos_alto"),
        sa.CheckConstraint("peso_kg > 0", name="ck_productos_peso"),
        sa.CheckConstraint("stock_minimo >= 0", name="ck_productos_stock_minimo"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ux_productos_sku", "productos", ["sku"], unique=True)
    op.create_index("ix_productos_categoria", "productos", ["categoria"])
    op.create_table(
        "inventario",
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("nivel_id", sa.Integer(), nullable=False),
        sa.Column("cantidad", sa.Numeric(14, 3), server_default="0", nullable=False),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("cantidad >= 0", name="ck_inventario_cantidad"),
        sa.ForeignKeyConstraint(["producto_id"], ["productos.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["nivel_id"], ["niveles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("producto_id", "nivel_id"),
    )
    op.create_index("ix_inventario_nivel_id", "inventario", ["nivel_id"])


def downgrade() -> None:
    op.drop_table("inventario")
    op.drop_table("productos")
