from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from tests.conftest import PASSWORD, ROLES, token_manual

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


def test_ac_01_login_valido_devuelve_token_y_rol(client: TestClient, usuarios) -> None:
    r = client.post(LOGIN, json={"username": "operario1", "password": PASSWORD})
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["token_type"] == "bearer"
    assert cuerpo["access_token"]
    assert cuerpo["expira_en"] == 480 * 60
    assert cuerpo["usuario"]["rol"] == "operario"
    assert "password_hash" not in cuerpo["usuario"]


def test_ac_01_username_no_distingue_mayusculas(client: TestClient, usuarios) -> None:
    r = client.post(LOGIN, json={"username": "Operario1", "password": PASSWORD})
    assert r.status_code == 200


def test_ac_02_password_incorrecta_da_401_sin_token(client: TestClient, usuarios) -> None:
    r = client.post(LOGIN, json={"username": "operario1", "password": "otra-clave"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Usuario o contraseña incorrectos"}
    assert "access_token" not in r.json()


def test_ac_02_usuario_inexistente_mismo_mensaje(client: TestClient, usuarios) -> None:
    r = client.post(LOGIN, json={"username": "fantasma", "password": PASSWORD})
    assert r.status_code == 401
    assert r.json() == {"detail": "Usuario o contraseña incorrectos"}


def test_ac_02_usuario_inactivo_no_inicia_sesion(client: TestClient, crear_usuario) -> None:
    crear_usuario("operario", activo=False)
    r = client.post(LOGIN, json={"username": "operario1", "password": PASSWORD})
    assert r.status_code == 401
    assert r.json() == {"detail": "Usuario o contraseña incorrectos"}


def test_login_sin_cuerpo_valido_da_422(client: TestClient) -> None:
    assert client.post(LOGIN, json={"username": "x"}).status_code == 422


@pytest.mark.parametrize("rol", ROLES)
def test_me_devuelve_el_usuario_de_cada_rol(client: TestClient, headers, rol: str) -> None:
    r = client.get(ME, headers=headers(rol))
    assert r.status_code == 200
    assert r.json()["rol"] == rol
    assert r.json()["username"] == f"{rol}1"


def test_ac_03_me_sin_token_da_401(client: TestClient) -> None:
    r = client.get(ME)
    assert r.status_code == 401
    assert r.json() == {"detail": "No autenticado"}


def test_ac_03_token_vencido_da_401(client: TestClient, usuarios) -> None:
    viejo = token_manual(usuarios["admin"].id, "admin", vence_en=timedelta(minutes=-1))
    assert client.get(ME, headers={"Authorization": f"Bearer {viejo}"}).status_code == 401


def test_ac_03_token_con_firma_mala_da_401(client: TestClient, usuarios) -> None:
    falso = token_manual(
        usuarios["admin"].id,
        "admin",
        vence_en=timedelta(hours=1),
        secreto="otro-secreto-largo-32-bytes-xxxx",
    )
    assert client.get(ME, headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_ac_03_token_basura_da_401(client: TestClient) -> None:
    assert client.get(ME, headers={"Authorization": "Bearer no-es-un-jwt"}).status_code == 401


def test_ac_03_usuario_desactivado_pierde_acceso_con_su_token(
    client: TestClient, db, usuarios, headers
) -> None:
    cab = headers("operario")
    assert client.get(ME, headers=cab).status_code == 200
    usuarios["operario"].activo = False
    db.commit()
    assert client.get(ME, headers=cab).status_code == 401


def test_rol_efectivo_es_el_de_la_bd(client: TestClient, db, usuarios, headers) -> None:
    cab = headers("admin")  # el token dice admin
    usuarios["admin"].rol = "consulta"
    db.commit()
    assert client.get(ME, headers=cab).json()["rol"] == "consulta"


def test_crear_admin_crea_un_admin_que_puede_iniciar_sesion(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    from contextlib import nullcontext

    from app import crear_admin

    monkeypatch.setattr(crear_admin, "SessionLocal", lambda: nullcontext(db))
    assert crear_admin.main(["Root", "Administrador", "--password", "una-clave-larga"]) == 0
    r = client.post(LOGIN, json={"username": "root", "password": "una-clave-larga"})
    assert r.status_code == 200
    assert r.json()["usuario"]["rol"] == "admin"


def test_crear_admin_rechaza_duplicado_y_clave_corta(
    db, usuarios, monkeypatch: pytest.MonkeyPatch
) -> None:
    from contextlib import nullcontext

    from app import crear_admin

    monkeypatch.setattr(crear_admin, "SessionLocal", lambda: nullcontext(db))
    assert crear_admin.main(["admin1", "Otro", "--password", "una-clave-larga"]) == 1
    assert crear_admin.main(["nuevo", "Nuevo", "--password", "corta"]) == 1


def test_crear_admin_rechaza_clave_de_mas_de_72_bytes(
    db, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from contextlib import nullcontext

    from app import crear_admin

    monkeypatch.setattr(crear_admin, "SessionLocal", lambda: nullcontext(db))
    assert crear_admin.main(["root", "Root", "--password", "a" * 73]) == 1
    assert "72 bytes" in capsys.readouterr().err
