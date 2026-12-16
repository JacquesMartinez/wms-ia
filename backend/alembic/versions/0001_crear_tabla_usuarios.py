"""crear tabla usuarios

Revision ID: 0001
Revises:
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("nombre", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("rol", sa.String(length=20), nullable=False),
        sa.Column("activo", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "rol IN ('admin','supervisor','operario','consulta')", name="ck_usuarios_rol"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ux_usuarios_username", "usuarios", ["username"], unique=True)


def downgrade() -> None:
    op.drop_index("ux_usuarios_username", table_name="usuarios")
    op.drop_table("usuarios")
