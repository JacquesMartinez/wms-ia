"""Sesiones de solo lectura de las herramientas MCP (ADR-03).

Usa `MCP_DATABASE_URL` (rol `wms_lectura`, solo SELECT) y, si está vacío, `DATABASE_URL`. Cada
sesión declara su transacción READ ONLY (PostgreSQL) y nunca confirma: aunque una herramienta
intentara escribir, la base de datos lo rechazaría.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_fabrica: sessionmaker[Session] | None = None


def url_lectura() -> str:
    ajustes = get_settings()
    return ajustes.mcp_database_url or ajustes.database_url


def usar_fabrica(fabrica: sessionmaker[Session] | None) -> None:
    """Sustituye la fábrica de sesiones (pruebas con SQLite en memoria); None la restablece."""
    global _fabrica
    _fabrica = fabrica


def _obtener_fabrica() -> sessionmaker[Session]:
    global _fabrica
    if _fabrica is None:
        motor = create_engine(url_lectura(), pool_pre_ping=True)
        _fabrica = sessionmaker(bind=motor, autoflush=False, expire_on_commit=False)
    return _fabrica


@contextmanager
def sesion_lectura() -> Iterator[Session]:
    sesion = _obtener_fabrica()()
    try:
        if sesion.get_bind().dialect.name == "postgresql":
            sesion.execute(text("SET TRANSACTION READ ONLY"))
        yield sesion
    finally:
        sesion.rollback()  # nunca se confirma nada
        sesion.close()
