"""crear tablas almacen y configuracion (una sola fila cada una)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "almacen",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("nombre", sa.String(length=100), nullable=False),
        sa.Column("largo_m", sa.Numeric(8, 2), nullable=False),
        sa.Column("ancho_m", sa.Numeric(8, 2), nullable=False),
        sa.Column("alto_m", sa.Numeric(6, 2), nullable=False),
        sa.Column("entrada_x", sa.Numeric(8, 2), server_default="0", nullable=False),
        sa.Column("entrada_z", sa.Numeric(8, 2), server_default="0", nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actualizado_por", sa.Integer(), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_almacen_una_fila"),
        sa.CheckConstraint("largo_m > 0", name="ck_almacen_largo"),
        sa.CheckConstraint("ancho_m > 0", name="ck_almacen_ancho"),
        sa.CheckConstraint("alto_m > 0", name="ck_almacen_alto"),
        sa.CheckConstraint("entrada_x BETWEEN 0 AND largo_m", name="ck_almacen_entrada_x"),
        sa.CheckConstraint("entrada_z BETWEEN 0 AND ancho_m", name="ck_almacen_entrada_z"),
        sa.ForeignKeyConstraint(["actualizado_por"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "configuracion",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("factor_reposicion", sa.Numeric(5, 2), server_default="2", nullable=False),
        sa.Column("ancho_min_pasillo_m", sa.Numeric(4, 2), server_default="2.50", nullable=False),
        sa.Column("ventana_rotacion_dias", sa.SmallInteger(), server_default="30", nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actualizado_por", sa.Integer(), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_configuracion_una_fila"),
        sa.CheckConstraint("factor_reposicion >= 1", name="ck_configuracion_factor"),
        sa.CheckConstraint("ancho_min_pasillo_m > 0", name="ck_configuracion_ancho_pasillo"),
        sa.CheckConstraint(
            "ventana_rotacion_dias BETWEEN 1 AND 365", name="ck_configuracion_ventana"
        ),
        sa.ForeignKeyConstraint(["actualizado_por"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    # Filas por defecto: existen aunque no se corra el seed (mismos valores que el seed del almacén).
    op.execute(
        "INSERT INTO almacen (id, nombre, largo_m, ancho_m, alto_m, entrada_x, entrada_z) "
        "VALUES (1, 'Almacén principal', 40, 25, 8, 0, 12)"
    )
    op.execute("INSERT INTO configuracion (id) VALUES (1)")


def downgrade() -> None:
    op.drop_table("configuracion")
    op.drop_table("almacen")
