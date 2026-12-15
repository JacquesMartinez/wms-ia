"""crear tabla movimientos (inmutable, RN-04) con CHECKs por tipo, indices y trigger en PostgreSQL

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
_INDICES = {
    "ix_mov_fecha": ["fecha DESC"],
    "ix_mov_producto_fecha": ["producto_id", "fecha DESC"],
    "ix_mov_usuario_fecha": ["usuario_id", "fecha DESC"],
    "ix_mov_origen_fecha": ["origen_nivel_id", "fecha DESC"],
    "ix_mov_destino_fecha": ["destino_nivel_id", "fecha DESC"],
    "ix_mov_tipo_fecha": ["tipo", "fecha DESC"],
}


def upgrade() -> None:
    op.create_table(
        "movimientos",
        sa.Column("id", _ID, nullable=False),
        sa.Column("tipo", sa.String(length=10), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("cantidad", sa.Numeric(14, 3), nullable=False),
        sa.Column("origen_nivel_id", sa.Integer(), nullable=True),
        sa.Column("destino_nivel_id", sa.Integer(), nullable=True),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column(
            "fecha", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("movimiento_ref_id", _ID, nullable=True),
        sa.Column("motivo", sa.Text(), nullable=True),
        sa.Column("sugerencia_id", sa.Integer(), nullable=True),
        sa.CheckConstraint("tipo IN ('ENTRADA','SALIDA','TRASLADO','AJUSTE')", name="ck_mov_tipo"),
        sa.CheckConstraint("cantidad > 0", name="ck_mov_cantidad"),
        sa.CheckConstraint(
            "tipo <> 'ENTRADA' OR (origen_nivel_id IS NULL AND destino_nivel_id IS NOT NULL)",
            name="ck_mov_entrada",
        ),
        sa.CheckConstraint(
            "tipo <> 'SALIDA' OR (origen_nivel_id IS NOT NULL AND destino_nivel_id IS NULL)",
            name="ck_mov_salida",
        ),
        sa.CheckConstraint(
            "tipo <> 'TRASLADO' OR (origen_nivel_id IS NOT NULL AND destino_nivel_id IS NOT NULL"
            " AND origen_nivel_id <> destino_nivel_id)",
            name="ck_mov_traslado",
        ),
        sa.CheckConstraint(
            "tipo <> 'AJUSTE' OR (movimiento_ref_id IS NOT NULL"
            " AND motivo IS NOT NULL AND length(trim(motivo)) > 0"
            " AND (origen_nivel_id IS NOT NULL OR destino_nivel_id IS NOT NULL)"
            " AND (origen_nivel_id IS NULL OR destino_nivel_id IS NULL"
            " OR origen_nivel_id <> destino_nivel_id))",
            name="ck_mov_ajuste",
        ),
        sa.CheckConstraint(
            "tipo = 'AJUSTE' OR movimiento_ref_id IS NULL", name="ck_mov_ref_solo_ajuste"
        ),
        sa.ForeignKeyConstraint(["producto_id"], ["productos.id"]),
        sa.ForeignKeyConstraint(["origen_nivel_id"], ["niveles.id"]),
        sa.ForeignKeyConstraint(["destino_nivel_id"], ["niveles.id"]),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.ForeignKeyConstraint(["movimiento_ref_id"], ["movimientos.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("movimiento_ref_id", name="ux_mov_movimiento_ref_id"),
        sa.UniqueConstraint("sugerencia_id", name="ux_mov_sugerencia_id"),
    )
    for nombre, columnas in _INDICES.items():
        op.create_index(nombre, "movimientos", [sa.text(c) for c in columnas])
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "CREATE FUNCTION fn_movimientos_inmutables() RETURNS trigger AS $$ "
            "BEGIN RAISE EXCEPTION 'Los movimientos no se pueden modificar ni eliminar'; "
            "END; $$ LANGUAGE plpgsql"
        )
        op.execute(
            "CREATE TRIGGER movimientos_inmutables BEFORE UPDATE OR DELETE ON movimientos "
            "FOR EACH ROW EXECUTE FUNCTION fn_movimientos_inmutables()"
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS movimientos_inmutables ON movimientos")
        op.execute("DROP FUNCTION IF EXISTS fn_movimientos_inmutables()")
    for nombre in _INDICES:
        op.drop_index(nombre, table_name="movimientos")
    op.drop_table("movimientos")
