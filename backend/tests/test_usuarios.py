import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.usuario import Usuario
from tests.conftest import PASSWORD

URL = "/api/v1/usuarios"
NUEVO = {"username": "ana", "nombre": "Ana Pérez", "password": "Clave-nueva-1", "rol": "supervisor"}


def _login(client: TestClient, username: str, password: str):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


def test_ac_06_admin_crea_supervisor_con_bcrypt_y_puede_iniciar_sesion(
    client: TestClient, headers, db: Session
) -> None:
    r = client.post(URL, json=NUEVO, headers=headers("admin"))
    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["rol"] == "supervisor" and cuerpo["activo"] is True
    assert set(cuerpo) == {"id", "username", "nombre", "rol", "activo", "creado_en"}
    guardado = db.scalar(select(Usuario).where(Usuario.username == "ana"))
    assert guardado.password_hash != NUEVO["password"]
    assert guardado.password_hash.startswith("$2")
    login = _login(client, "ana", NUEVO["password"])
    assert login.status_code == 200 and login.json()["usuario"]["rol"] == "supervisor"


@pytest.mark.parametrize("username", ["ana", "ANA", "Ana"])
def test_ac_06_username_duplicado_da_409_sin_importar_mayusculas(
    client: TestClient, headers, username: str
) -> None:
    assert client.post(URL, json=NUEVO, headers=headers("admin")).status_code == 201
    r = client.post(URL, json={**NUEVO, "username": username}, headers=headers("admin"))
    assert r.status_code == 409


@pytest.mark.parametrize(
    "cambio",
    [
        {"username": "a"},
        {"username": "con espacio"},
        {"password": "corta"},
        {"password": "x" * 73},
        {"rol": "jefe"},
        {"nombre": ""},
    ],
)
def test_crear_usuario_invalido_da_422(client: TestClient, headers, cambio: dict) -> None:
    r = client.post(URL, json={**NUEVO, **cambio}, headers=headers("admin"))
    assert r.status_code == 422


def test_editar_rol_y_nombre(client: TestClient, headers, usuarios) -> None:
    uid = usuarios["operario"].id
    r = client.patch(
        URL + f"/{uid}", json={"rol": "supervisor", "nombre": "Nuevo"}, headers=headers("admin")
    )
    assert r.status_code == 200
    assert r.json()["rol"] == "supervisor" and r.json()["nombre"] == "Nuevo"
    assert _login(client, "operario1", PASSWORD).json()["usuario"]["rol"] == "supervisor"


def test_cambiar_password(client: TestClient, headers, usuarios) -> None:
    uid = usuarios["operario"].id
    r = client.patch(URL + f"/{uid}", json={"password": "Otra-clave-99"}, headers=headers("admin"))
    assert r.status_code == 200
    assert _login(client, "operario1", PASSWORD).status_code == 401
    assert _login(client, "operario1", "Otra-clave-99").status_code == 200


def test_desactivar_usuario_no_inicia_sesion_ni_usa_su_token(
    client: TestClient, headers, usuarios
) -> None:
    cabecera = headers("operario")
    assert client.get("/api/v1/auth/me", headers=cabecera).status_code == 200
    uid = usuarios["operario"].id
    r = client.patch(URL + f"/{uid}", json={"activo": False}, headers=headers("admin"))
    assert r.status_code == 200 and r.json()["activo"] is False
    assert _login(client, "operario1", PASSWORD).status_code == 401
    assert client.get("/api/v1/auth/me", headers=cabecera).status_code == 401


def test_ultimo_admin_no_se_desactiva_ni_pierde_rol(client: TestClient, headers, usuarios) -> None:
    uid = usuarios["admin"].id
    for cambio in ({"activo": False}, {"rol": "supervisor"}):
        r = client.patch(URL + f"/{uid}", json=cambio, headers=headers("admin"))
        assert r.status_code == 409
        assert (
            r.json()["detail"]
            == "No puede desactivar ni quitar el rol al último administrador activo"
        )


def test_con_otro_admin_activo_se_puede_quitar_el_rol(
    client: TestClient, headers, usuarios, crear_usuario
) -> None:
    crear_usuario("admin", username="admin2")
    r = client.patch(
        URL + f"/{usuarios['admin'].id}", json={"rol": "operario"}, headers=headers("admin")
    )
    assert r.status_code == 200


def test_otro_admin_inactivo_no_cuenta_como_respaldo(
    client: TestClient, headers, usuarios, crear_usuario
) -> None:
    crear_usuario("admin", activo=False, username="admin2")
    r = client.patch(
        URL + f"/{usuarios['admin'].id}", json={"activo": False}, headers=headers("admin")
    )
    assert r.status_code == 409


def test_obtener_y_404(client: TestClient, headers, usuarios) -> None:
    ok = client.get(URL + f"/{usuarios['consulta'].id}", headers=headers("admin"))
    assert ok.status_code == 200 and ok.json()["username"] == "consulta1"
    assert client.get(URL + "/9999", headers=headers("admin")).status_code == 404
    assert (
        client.patch(URL + "/9999", json={"activo": False}, headers=headers("admin")).status_code
        == 404
    )


def test_patch_invalido_da_422(client: TestClient, headers, usuarios) -> None:
    uid = usuarios["operario"].id
    for cuerpo in ({"rol": "jefe"}, {"password": "corta"}, {"activo": "quizas"}):
        assert (
            client.patch(URL + f"/{uid}", json=cuerpo, headers=headers("admin")).status_code == 422
        )


def test_listar_filtra_y_pagina(client: TestClient, headers, usuarios, crear_usuario) -> None:
    crear_usuario("operario", activo=False, username="op2")
    h = headers("admin")
    todo = client.get(URL, headers=h).json()
    assert set(todo) == {"items", "total", "pagina", "tamano"}
    assert todo["total"] == 5 and todo["pagina"] == 1 and todo["tamano"] == 50
    assert "password_hash" not in todo["items"][0]
    assert client.get(URL, params={"rol": "operario"}, headers=h).json()["total"] == 2
    assert client.get(URL, params={"activo": False}, headers=h).json()["total"] == 1
    p2 = client.get(URL, params={"pagina": 2, "tamano": 2}, headers=h).json()
    assert len(p2["items"]) == 2 and p2["total"] == 5
    assert client.get(URL, params={"tamano": 201}, headers=h).status_code == 422
    assert client.get(URL, params={"rol": "jefe"}, headers=h).status_code == 422


ENDPOINTS = [
    ("GET", URL),
    ("POST", URL),
    ("GET", URL + "/1"),
    ("PATCH", URL + "/1"),
]


@pytest.mark.parametrize(("metodo", "ruta"), ENDPOINTS)
def test_ac_05_sin_token_da_401(client: TestClient, metodo: str, ruta: str) -> None:
    assert client.request(metodo, ruta, json={}).status_code == 401


@pytest.mark.parametrize("rol", ["supervisor", "operario", "consulta"])
@pytest.mark.parametrize(("metodo", "ruta"), ENDPOINTS)
def test_ac_05_roles_no_admin_dan_403(
    client: TestClient, headers, metodo: str, ruta: str, rol: str
) -> None:
    assert client.request(metodo, ruta, json={}, headers=headers(rol)).status_code == 403


def test_edicion_bloquea_admins_activos_ordenados_antes_de_la_fila(
    client: TestClient, headers, usuarios, crear_usuario, db: Session, monkeypatch
) -> None:
    from sqlalchemy import event

    crear_usuario("admin", username="admin2")
    sentencias: list[str] = []
    motor = db.get_bind()
    event.listen(motor, "before_cursor_execute", lambda c, cur, st, *a: sentencias.append(st))
    r = client.patch(
        URL + f"/{usuarios['operario'].id}", json={"nombre": "X"}, headers=headers("admin")
    )
    assert r.status_code == 200
    lock = next(
        i for i, s in enumerate(sentencias) if "usuarios.rol" in s and "ORDER BY usuarios.id" in s
    )
    fila = next(
        i
        for i, s in enumerate(sentencias)
        if "usuarios.id = ?" in s and "ORDER BY" not in s and i > lock
    )
    assert lock < fila


def test_deadlock_se_convierte_en_409(
    client: TestClient, headers, usuarios, db: Session, monkeypatch
) -> None:
    from sqlalchemy.exc import OperationalError

    def falla() -> None:
        raise OperationalError("COMMIT", {}, Exception("deadlock detected"))

    monkeypatch.setattr(db, "commit", falla)
    r = client.patch(
        URL + f"/{usuarios['operario'].id}", json={"nombre": "X"}, headers=headers("admin")
    )
    assert r.status_code == 409
    assert "concurrencia" in r.json()["detail"]
