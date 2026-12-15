"""indices GIN pg_trgm sobre productos.nombre y productos.sku (AC-29); solo PostgreSQL

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _es_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    if not _es_postgres():
        return
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE INDEX ix_productos_nombre_trgm ON productos USING gin (nombre gin_trgm_ops)")
    op.execute("CREATE INDEX ix_productos_sku_trgm ON productos USING gin (sku gin_trgm_ops)")


def downgrade() -> None:
    if _es_postgres():
        op.execute("DROP INDEX IF EXISTS ix_productos_sku_trgm")
        op.execute("DROP INDEX IF EXISTS ix_productos_nombre_trgm")
