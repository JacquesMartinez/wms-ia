from fastapi.testclient import TestClient

from app.core.config import get_settings


def test_health_devuelve_ok(client: TestClient) -> None:
    respuesta = client.get("/api/v1/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"status": "ok"}


def test_health_sin_prefijo_api_devuelve_404(client: TestClient) -> None:
    assert client.get("/health").status_code == 404


def test_cors_permite_origen_configurado(client: TestClient) -> None:
    origen = get_settings().cors_origins_lista[0]
    respuesta = client.get("/api/v1/health", headers={"Origin": origen})
    assert respuesta.headers["access-control-allow-origin"] == origen


def test_cors_rechaza_origen_no_permitido(client: TestClient) -> None:
    respuesta = client.options(
        "/api/v1/health",
        headers={"Origin": "https://otro.ejemplo.com", "Access-Control-Request-Method": "GET"},
    )
    assert respuesta.status_code == 400
    assert "access-control-allow-origin" not in respuesta.headers
