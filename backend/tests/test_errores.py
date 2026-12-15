import pytest
from fastapi.testclient import TestClient

from app.core.db import get_db
from app.core.errores import traducir_error
from app.main import app
from app.services import ubicacion_service

U = "/api/v1/ubicaciones"


def test_422_global_tiene_formato_detail_y_errores_en_usuarios(client: TestClient, headers) -> None:
    r = client.post(
        "/api/v1/usuarios",
        json={"username": "ab", "nombre": "", "password": "x", "rol": "jefe"},
        headers=headers("admin"),
    )
    assert r.status_code == 422
    cuerpo = r.json()
    assert cuerpo["detail"] == "Datos inválidos"
    por_campo = {e["campo"]: e["mensaje"] for e in cuerpo["errores"]}
    assert por_campo["nombre"] == "Debe tener al menos 1 caracteres"
    assert por_campo["rol"].startswith("Debe ser uno de: ")
    assert "Value error" not in por_campo["username"]
    assert set(por_campo) >= {"username", "nombre", "password", "rol"}


def test_422_global_aplica_a_auth_y_a_query(client: TestClient, headers) -> None:
    r = client.post("/api/v1/auth/login", json={"username": "x"})
    assert r.json() == {
        "detail": "Datos inválidos",
        "errores": [{"campo": "password", "mensaje": "Este campo es obligatorio"}],
    }
    r = client.get("/api/v1/usuarios", params={"tamano": 201}, headers=headers("admin"))
    assert r.json()["errores"] == [{"campo": "tamano", "mensaje": "Debe ser menor o igual a 200"}]


def test_422_json_invalido_y_tipos_numericos(client: TestClient, headers) -> None:
    h = {**headers("admin"), "Content-Type": "application/json"}
    r = client.post(f"{U}/zonas", content="{no es json", headers=h)
    assert r.status_code == 422
    assert r.json()["errores"][0]["mensaje"] == "El cuerpo no es un JSON válido"
    r = client.post(
        f"{U}/niveles", json={"estante_id": "x", "numero": 1.5}, headers=headers("admin")
    )
    mensajes = {e["campo"]: e["mensaje"] for e in r.json()["errores"]}
    assert mensajes["estante_id"] == "Debe ser un número entero"
    assert mensajes["numero"] == "Debe ser un número entero"


def test_mensajes_propios_pasan_tal_cual(client: TestClient, headers) -> None:
    r = client.put(
        "/api/v1/configuracion",
        json={"factor_reposicion": 0.5, "ancho_min_pasillo_m": 2, "ventana_rotacion_dias": 30},
        headers=headers("admin"),
    )
    assert r.json()["errores"] == [
        {
            "campo": "factor_reposicion",
            "mensaje": "El factor de reposición debe ser mayor o igual a 1",
        }
    ]


@pytest.mark.parametrize(
    ("tipo", "ctx", "esperado"),
    [
        ("greater_than", {"gt": 0}, "Debe ser mayor que 0"),
        ("greater_than_equal", {"ge": 1}, "Debe ser mayor o igual a 1"),
        ("less_than", {"lt": 5}, "Debe ser menor que 5"),
        ("string_too_long", {"max_length": 10}, "Debe tener como máximo 10 caracteres"),
        ("string_pattern_mismatch", {"pattern": "x"}, "Tiene un formato no válido"),
        ("decimal_parsing", {}, "Debe ser un número"),
        ("float_parsing", {}, "Debe ser un número"),
        ("literal_error", {"expected": "'a'"}, "Debe ser uno de: 'a'"),
        ("value_error", {}, "msg propio"),
    ],
)
def test_traducir_error_tipos_estandar(tipo: str, ctx: dict, esperado: str) -> None:
    assert traducir_error({"type": tipo, "ctx": ctx, "msg": "Value error, msg propio"}) == esperado


def test_integrity_error_no_previsto_da_409_y_la_sesion_sigue_usable(
    client: TestClient, headers, monkeypatch, db
) -> None:
    """Carrera: otro usuario crea un pasillo entre la comprobación y el DELETE de la zona."""

    def get_db_con_rollback():  # como get_db real: rollback si la petición falla
        try:
            yield db
        except Exception:
            db.rollback()
            raise

    app.dependency_overrides[get_db] = get_db_con_rollback
    h = headers("admin")
    zona = client.post(f"{U}/zonas", json={"codigo": "A", "nombre": "A"}, headers=h).json()
    client.post(f"{U}/pasillos", json={"zona_id": zona["id"], "codigo": "1"}, headers=h)
    monkeypatch.setattr(ubicacion_service, "_existe", lambda *_: False)
    r = client.delete(f"{U}/zonas/{zona['id']}", headers=h)
    assert (r.status_code, r.json()) == (409, {"detail": "Conflicto con datos existentes"})
    monkeypatch.undo()
    assert [z["codigo"] for z in client.get(f"{U}/zonas", headers=h).json()] == ["A"]
