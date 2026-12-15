import os

# Entorno fijo para las pruebas, antes de importar la app: nunca se llama al LLM real
# y no se depende de un .env local.
os.environ["LLM_PROVIDER"] = "mock"
os.environ["LLM_API_KEY"] = ""
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.db import Base, get_db
from app.core.seguridad import ALGORITMO, crear_token, hashear_password
from app.main import app
from app.models.usuario import Usuario

ROLES = ("admin", "supervisor", "operario", "consulta")
PASSWORD = "Clave-segura-1"


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def crear_usuario(db: Session) -> Callable[..., Usuario]:
    """Fabrica de usuarios: crear_usuario("operario", activo=False, username="x")."""

    def _crear(rol: str, activo: bool = True, username: str | None = None) -> Usuario:
        usuario = Usuario(
            username=username or f"{rol}1",
            nombre=f"Usuario {rol}",
            password_hash=hashear_password(PASSWORD),
            rol=rol,
            activo=activo,
        )
        db.add(usuario)
        db.commit()
        return usuario

    return _crear


@pytest.fixture
def usuarios(crear_usuario: Callable[..., Usuario]) -> dict[str, Usuario]:
    """Un usuario activo por rol (username = rol + '1', clave PASSWORD)."""
    return {rol: crear_usuario(rol) for rol in ROLES}


@pytest.fixture
def token(usuarios: dict[str, Usuario]) -> Callable[[str], str]:
    """token("admin") -> JWT válido del usuario de ese rol."""
    return lambda rol: crear_token(usuarios[rol].id, rol)[0]


@pytest.fixture
def headers(token: Callable[[str], str]) -> Callable[[str], dict[str, str]]:
    """headers("operario") -> {"Authorization": "Bearer ..."}."""
    return lambda rol: {"Authorization": f"Bearer {token(rol)}"}


def token_manual(
    usuario_id: int, rol: str, *, vence_en: timedelta, secreto: str | None = None
) -> str:
    """JWT con caducidad y/o firma controladas, para pruebas de token vencido o falsificado."""
    import jwt

    ahora = datetime.now(UTC)
    claims = {"sub": str(usuario_id), "rol": rol, "iat": ahora, "exp": ahora + vence_en}
    return jwt.encode(claims, secreto or get_settings().jwt_secret, algorithm=ALGORITMO)
