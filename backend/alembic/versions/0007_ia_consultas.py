"""crear tabla ia_consultas (auditoria de IA: chat, sugerencias y layout)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ia_consultas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(length=12), nullable=False),
        sa.Column("pregunta", sa.Text(), nullable=False),
        sa.Column("respuesta", sa.Text(), nullable=True),
        sa.Column(
            "herramientas",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            server_default="[]",
            nullable=False,
        ),
        sa.Column("proveedor", sa.String(length=20), nullable=False),
        sa.Column("modelo", sa.String(length=100), nullable=True),
        sa.Column("estado", sa.String(length=10), nullable=False),
        sa.Column("resultado_sugerencia", sa.String(length=10), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("duracion_ms", sa.Integer(), nullable=True),
        sa.Column("tokens_entrada", sa.Integer(), nullable=True),
        sa.Column("tokens_salida", sa.Integer(), nullable=True),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("tipo IN ('chat','sugerencia','layout')", name="ck_iac_tipo"),
        sa.CheckConstraint("estado IN ('ok','error','fallback')", name="ck_iac_estado"),
        sa.CheckConstraint(
            "resultado_sugerencia IS NULL OR resultado_sugerencia IN "
            "('pendiente','aceptada','ignorada')",
            name="ck_iac_resultado",
        ),
        sa.CheckConstraint(
            "(tipo = 'sugerencia' AND resultado_sugerencia IS NOT NULL)"
            " OR (tipo <> 'sugerencia' AND resultado_sugerencia IS NULL)",
            name="ck_iac_resultado_sugerencia",
        ),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_iac_usuario_creado", "ia_consultas", ["usuario_id", sa.text("creado_en DESC")]
    )
    op.create_index("ix_iac_tipo_creado", "ia_consultas", ["tipo", sa.text("creado_en DESC")])


def downgrade() -> None:
    op.drop_index("ix_iac_tipo_creado", table_name="ia_consultas")
    op.drop_index("ix_iac_usuario_creado", table_name="ia_consultas")
    op.drop_table("ia_consultas")
