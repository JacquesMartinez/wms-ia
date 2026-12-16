import os

# Entorno fijo para las pruebas, antes de importar la app: nunca se llama al LLM real
# y no se depende de un .env local.
os.environ["LLM_PROVIDER"] = "mock"
os.environ["LLM_API_KEY"] = ""
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.db import Base, get_db
from app.core.seguridad import ALGORITMO, crear_token, hashear_password
from app.main import app
from app.models.estante import Estante
from app.models.inventario import Inventario
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.usuario import Usuario
from app.models.zona import Zona
from mcp_server import db as mcp_db

ROLES = ("admin", "supervisor", "operario", "consulta")
PASSWORD = "Clave-segura-1"


def _activar_fk(conexion, _) -> None:  # type: ignore[no-untyped-def]
    conexion.execute("PRAGMA foreign_keys=ON")  # data-model.md: FK activas en SQLite de pruebas


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(engine, "connect", _activar_fk)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def mcp_bd(db: Session) -> Iterator[None]:
    """Las herramientas MCP leen la misma BD en memoria de la prueba (en producción: wms_lectura)."""
    mcp_db.usar_fabrica(sessionmaker(bind=db.get_bind(), expire_on_commit=False))
    yield
    mcp_db.usar_fabrica(None)


@pytest.fixture
def client(db: Session, mcp_bd: None) -> Iterator[TestClient]:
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


@pytest.fixture
def crear_nivel(db: Session) -> Callable[..., Nivel]:
    """Fabrica de niveles con su cadena zona > pasillo > estante (se reutiliza la del código).

    crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="A", pasillo="1", estante="E1", numero=1)
    """

    def _crear(
        capacidad_kg: float | str = 1000,
        capacidad_m3: float | str = 10,
        zona: str = "A",
        pasillo: str = "1",
        estante: str = "E1",
        numero: int = 1,
    ) -> Nivel:
        z = db.query(Zona).filter_by(codigo=zona).first() or Zona(
            codigo=zona, nombre=f"Zona {zona}"
        )
        db.add(z)
        db.flush()
        p = db.query(Pasillo).filter_by(zona_id=z.id, codigo=pasillo).first() or Pasillo(
            zona_id=z.id, codigo=pasillo
        )
        db.add(p)
        db.flush()
        e = db.query(Estante).filter_by(pasillo_id=p.id, codigo=estante).first() or Estante(
            pasillo_id=p.id, codigo=estante, largo_m=2, fondo_m=1, alto_m=3
        )
        db.add(e)
        db.flush()
        nivel = Nivel(
            estante_id=e.id,
            numero=numero,
            alto_m=1,
            capacidad_kg=Decimal(str(capacidad_kg)),
            capacidad_m3=Decimal(str(capacidad_m3)),
        )
        db.add(nivel)
        db.commit()
        return nivel

    return _crear


@pytest.fixture
def poner_stock(db: Session) -> Callable[..., Producto]:
    """poner_stock(nivel, cantidad, peso_kg=1, volumen_m3=0.001, sku="P1"): inserta inventario."""

    def _poner(
        nivel: Nivel,
        cantidad: float | str,
        peso_kg: float | str = 1,
        lado_m: float | str = "0.1",
        sku: str = "P1",
    ) -> Producto:
        producto = db.query(Producto).filter_by(sku=sku).first()
        if producto is None:
            producto = Producto(
                sku=sku,
                nombre=f"Producto {sku}",
                categoria="General",
                largo_m=Decimal(str(lado_m)),
                ancho_m=Decimal(str(lado_m)),
                alto_m=Decimal(str(lado_m)),
                peso_kg=Decimal(str(peso_kg)),
            )
            db.add(producto)
            db.flush()
        db.add(
            Inventario(producto_id=producto.id, nivel_id=nivel.id, cantidad=Decimal(str(cantidad)))
        )
        db.commit()
        return producto

    return _poner


@pytest.fixture
def estructura_bd(db: Session) -> Session:
    """Almacén 40x25x8 con la estructura del seed (3 zonas, 18 estantes, 54 niveles), sin movimientos."""
    from app import seed

    seed.asegurar_almacen(db)
    seed.asegurar_estructura(db, seed.Resumen())
    return db
