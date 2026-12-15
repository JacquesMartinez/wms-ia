"""crear tablas zonas, pasillos, estantes y niveles

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "zonas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("codigo", sa.String(length=10), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ux_zonas_codigo", "zonas", ["codigo"], unique=True)
    op.create_table(
        "pasillos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("zona_id", sa.Integer(), nullable=False),
        sa.Column("codigo", sa.String(length=10), nullable=False),
        sa.Column("ancho_m", sa.Numeric(5, 2), server_default="3.00", nullable=False),
        sa.CheckConstraint("ancho_m > 0", name="ck_pasillos_ancho"),
        sa.ForeignKeyConstraint(["zona_id"], ["zonas.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("zona_id", "codigo", name="ux_pasillos_zona_codigo"),
    )
    op.create_index("ix_pasillos_zona_id", "pasillos", ["zona_id"])
    op.create_table(
        "estantes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("pasillo_id", sa.Integer(), nullable=False),
        sa.Column("codigo", sa.String(length=10), nullable=False),
        sa.Column("largo_m", sa.Numeric(6, 2), nullable=False),
        sa.Column("fondo_m", sa.Numeric(6, 2), nullable=False),
        sa.Column("alto_m", sa.Numeric(6, 2), nullable=False),
        sa.CheckConstraint("largo_m > 0", name="ck_estantes_largo"),
        sa.CheckConstraint("fondo_m > 0", name="ck_estantes_fondo"),
        sa.CheckConstraint("alto_m > 0", name="ck_estantes_alto"),
        sa.ForeignKeyConstraint(["pasillo_id"], ["pasillos.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pasillo_id", "codigo", name="ux_estantes_pasillo_codigo"),
    )
    op.create_index("ix_estantes_pasillo_id", "estantes", ["pasillo_id"])
    op.create_table(
        "niveles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("estante_id", sa.Integer(), nullable=False),
        sa.Column("numero", sa.SmallInteger(), nullable=False),
        sa.Column("alto_m", sa.Numeric(6, 2), nullable=False),
        sa.Column("capacidad_kg", sa.Numeric(10, 2), nullable=False),
        sa.Column("capacidad_m3", sa.Numeric(10, 3), nullable=False),
        sa.Column("activo", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.CheckConstraint("numero >= 1", name="ck_niveles_numero"),
        sa.CheckConstraint("alto_m > 0", name="ck_niveles_alto"),
        sa.CheckConstraint("capacidad_kg > 0", name="ck_niveles_capacidad_kg"),
        sa.CheckConstraint("capacidad_m3 > 0", name="ck_niveles_capacidad_m3"),
        sa.ForeignKeyConstraint(["estante_id"], ["estantes.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("estante_id", "numero", name="ux_niveles_estante_numero"),
    )
    op.create_index("ix_niveles_estante_id", "niveles", ["estante_id"])


def downgrade() -> None:
    op.drop_table("niveles")
    op.drop_table("estantes")
    op.drop_table("pasillos")
    op.drop_table("zonas")
