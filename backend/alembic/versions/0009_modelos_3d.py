"""crear modelos_3d (layouts 3D versionados, RN-09)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "modelos_3d",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(length=10), server_default="borrador", nullable=False),
        sa.Column("layout", _JSON, nullable=False),
        sa.Column("valido", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("errores", _JSON, server_default="[]", nullable=False),
        sa.Column("advertencias", _JSON, server_default="[]", nullable=False),
        sa.Column("origen", sa.String(length=12), nullable=False),
        sa.Column("estructura_hash", sa.String(length=64), nullable=False),
        sa.Column("ia_consulta_id", sa.Integer(), nullable=True),
        sa.Column("creado_por", sa.Integer(), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("publicado_por", sa.Integer(), nullable=True),
        sa.Column("publicado_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("estado IN ('borrador','publicado','archivado')", name="ck_m3d_estado"),
        sa.CheckConstraint("origen IN ('ia','determinista','manual')", name="ck_m3d_origen"),
        sa.CheckConstraint("estado <> 'publicado' OR valido", name="ck_m3d_publicado_valido"),
        sa.CheckConstraint(
            "estado = 'borrador' OR (publicado_por IS NOT NULL AND publicado_en IS NOT NULL)",
            name="ck_m3d_datos_publicacion",
        ),
        sa.ForeignKeyConstraint(["ia_consulta_id"], ["ia_consultas.id"]),
        sa.ForeignKeyConstraint(["creado_por"], ["usuarios.id"]),
        sa.ForeignKeyConstraint(["publicado_por"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version", name="ux_modelos_3d_version"),
    )
    for nombre, estado in (("un_publicado", "publicado"), ("un_borrador", "borrador")):
        donde = sa.text(f"estado = '{estado}'")
        op.create_index(
            f"ux_modelos_3d_{nombre}",
            "modelos_3d",
            ["estado"],
            unique=True,
            postgresql_where=donde,
            sqlite_where=donde,
        )


def downgrade() -> None:
    op.drop_index("ux_modelos_3d_un_borrador", table_name="modelos_3d")
    op.drop_index("ux_modelos_3d_un_publicado", table_name="modelos_3d")
    op.drop_table("modelos_3d")
