import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import Settings


def test_salud_con_bd_ok(client: TestClient) -> None:
    respuesta = client.get("/api/v1/salud")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok", "bd": "ok", "llm_proveedor": "mock"}


def test_salud_con_bd_caida_devuelve_503(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falla(*_args: object, **_kwargs: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("sin conexión"))

    monkeypatch.setattr(db, "execute", falla)
    respuesta = client.get("/api/v1/salud")
    assert respuesta.status_code == 503
    assert respuesta.json()["bd"] == "error"
    assert respuesta.json()["estado"] == "degradado"


def test_cors_origins_rechaza_comodin() -> None:
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(cors_origins="*")
