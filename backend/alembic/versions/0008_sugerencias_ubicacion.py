"""crear sugerencias_ubicacion y la FK de movimientos.sugerencia_id (RN-07)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sugerencias_ubicacion",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("cantidad", sa.Numeric(14, 3), nullable=False),
        sa.Column("origen_nivel_id", sa.Integer(), nullable=True),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(length=12), server_default="pendiente", nullable=False),
        sa.Column(
            "propuestas",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("fuente", sa.String(length=12), nullable=False),
        sa.Column("nivel_confirmado_id", sa.Integer(), nullable=True),
        sa.Column("confirmada_por", sa.Integer(), nullable=True),
        sa.Column("ia_consulta_id", sa.Integer(), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("resuelta_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("cantidad > 0", name="ck_sug_cantidad"),
        sa.CheckConstraint("estado IN ('pendiente','confirmada','ignorada')", name="ck_sug_estado"),
        sa.CheckConstraint("fuente IN ('llm','determinista')", name="ck_sug_fuente"),
        sa.CheckConstraint(
            "estado <> 'confirmada' OR (nivel_confirmado_id IS NOT NULL"
            " AND confirmada_por IS NOT NULL AND resuelta_en IS NOT NULL)",
            name="ck_sug_confirmada",
        ),
        sa.ForeignKeyConstraint(["producto_id"], ["productos.id"]),
        sa.ForeignKeyConstraint(["origen_nivel_id"], ["niveles.id"]),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.ForeignKeyConstraint(["nivel_confirmado_id"], ["niveles.id"]),
        sa.ForeignKeyConstraint(["confirmada_por"], ["usuarios.id"]),
        sa.ForeignKeyConstraint(["ia_consulta_id"], ["ia_consultas.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_sug_usuario_creado", "sugerencias_ubicacion", ["usuario_id", sa.text("creado_en DESC")]
    )
    op.create_index("ix_sug_estado", "sugerencias_ubicacion", ["estado"])
    # La columna y su UNIQUE existen desde 0006; aquí llega la FK. Batch por compatibilidad SQLite.
    with op.batch_alter_table("movimientos") as lote:
        lote.create_foreign_key(
            "fk_mov_sugerencia_id", "sugerencias_ubicacion", ["sugerencia_id"], ["id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("movimientos") as lote:
        lote.drop_constraint("fk_mov_sugerencia_id", type_="foreignkey")
    op.drop_index("ix_sug_estado", table_name="sugerencias_ubicacion")
    op.drop_index("ix_sug_usuario_creado", table_name="sugerencias_ubicacion")
    op.drop_table("sugerencias_ubicacion")
