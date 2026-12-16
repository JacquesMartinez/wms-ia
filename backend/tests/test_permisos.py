import re
from collections.abc import Iterator

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import bloquear_escritura_consulta, require_roles
from app.main import app
from tests.conftest import ROLES

ESCRITURA = {"POST", "PUT", "PATCH", "DELETE"}
LISTA_BLANCA = {("POST", "/api/v1/auth/login"), ("POST", "/api/v1/ia/chat")}
CREAR = require_roles("admin", "supervisor", "operario")
SOLO_ADMIN = require_roles("admin")
TODOS = require_roles(*ROLES)
SIN_PERMISO = "No tiene permisos para realizar esta acción"


def _rutas_escritura() -> Iterator[tuple[str, str]]:
    """Todas las rutas /api/v1 de escritura registradas, con {param} reemplazado por 1."""
    for ruta in app.routes:
        if isinstance(ruta, APIRoute) and ruta.path.startswith("/api/v1"):
            for metodo in sorted(ruta.methods & ESCRITURA):
                yield metodo, re.sub(r"\{[^}]+\}", "1", ruta.path)


PUBLICAS = {
    ("POST", "/api/v1/auth/login"),
    ("GET", "/api/v1/salud"),
    ("GET", "/api/v1/health"),
}


def _rutas_get() -> Iterator[tuple[str, str]]:
    for ruta in app.routes:
        if isinstance(ruta, APIRoute) and ruta.path.startswith("/api/v1") and "GET" in ruta.methods:
            yield "GET", re.sub(r"\{[^}]+\}", "1", ruta.path)


RUTAS = sorted(set(_rutas_escritura()))
# AC-03: toda ruta /api/v1 no publica (lectura y escritura) exige token.
RUTAS_PROTEGIDAS = sorted((set(RUTAS) | set(_rutas_get())) - PUBLICAS)
RUTAS_ESCRITURA_PROTEGIDAS = [r for r in RUTAS if r not in PUBLICAS]
# P-06: PUT/PATCH/DELETE de movimientos responden 405 a todos los roles.
RUTAS_403 = [
    r
    for r in RUTAS_ESCRITURA_PROTEGIDAS
    if r not in LISTA_BLANCA
    and not (r[0] in {"PUT", "PATCH", "DELETE"} and r[1].startswith("/api/v1/movimientos/"))
]


@pytest.mark.parametrize(("metodo", "ruta"), RUTAS_PROTEGIDAS)
def test_ac_03_toda_ruta_protegida_sin_token_da_401(
    client: TestClient, metodo: str, ruta: str
) -> None:
    assert client.request(metodo, ruta, json={}).status_code == 401


@pytest.mark.parametrize(("metodo", "ruta"), RUTAS_403)
def test_ac_04_consulta_no_escribe_en_ninguna_ruta(
    client: TestClient, headers, metodo: str, ruta: str
) -> None:
    r = client.request(metodo, ruta, json={}, headers=headers("consulta"))
    assert r.status_code == 403
    assert r.json() == {"detail": SIN_PERMISO}


@pytest.mark.parametrize("metodo", ["PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("rol", ROLES)
def test_movimientos_no_se_modifican_405_para_todos(
    client: TestClient, headers, metodo: str, rol: str
) -> None:
    """P-06: el 405 llega antes que la guardia RN-08 (consulta no recibe 403)."""
    assert any(
        r.path.startswith("/api/v1/movimientos") for r in app.routes if isinstance(r, APIRoute)
    )
    assert client.request(metodo, "/api/v1/movimientos/1", headers=headers(rol)).status_code == 405


# --- Guardia y dependencias sobre rutas ficticias (valen aunque no haya endpoints de negocio) ---


@pytest.fixture
def cliente_ficticio(db: Session) -> Iterator[TestClient]:
    mini = FastAPI()
    api = APIRouter(prefix="/api/v1", dependencies=[Depends(bloquear_escritura_consulta)])

    @api.post("/cosas")
    def crear(_=Depends(CREAR)) -> dict[str, str]:
        return {"ok": "creada"}

    @api.post("/solo-admin")
    def solo_admin(_=Depends(SOLO_ADMIN)) -> dict[str, str]:
        return {"ok": "admin"}

    @api.post("/sin-dependencia-de-rol")
    def sin_rol() -> dict[str, str]:  # un endpoint olvidado: la guardia global igual protege
        return {"ok": "olvidado"}

    @api.post("/ia/chat")
    def chat(_=Depends(TODOS)) -> dict[str, str]:
        return {"ok": "chat"}

    @api.get("/cosas")
    def listar(_=Depends(TODOS)) -> dict[str, str]:
        return {"ok": "lista"}

    mini.include_router(api)
    mini.dependency_overrides[get_db] = lambda: db
    return TestClient(mini)


def test_ac_04_guardia_bloquea_escritura_de_consulta_aunque_falte_require_roles(
    cliente_ficticio: TestClient, headers
) -> None:
    r = cliente_ficticio.post("/api/v1/sin-dependencia-de-rol", headers=headers("consulta"))
    assert r.status_code == 403
    assert r.json() == {"detail": SIN_PERMISO}


def test_ac_04_consulta_si_puede_leer_y_usar_el_chat(cliente_ficticio: TestClient, headers) -> None:
    assert cliente_ficticio.get("/api/v1/cosas", headers=headers("consulta")).status_code == 200
    assert cliente_ficticio.post("/api/v1/ia/chat", headers=headers("consulta")).status_code == 200


@pytest.mark.parametrize("rol", ["supervisor", "operario", "consulta"])
def test_ac_05_rol_fuera_de_la_lista_da_403(
    cliente_ficticio: TestClient, headers, rol: str
) -> None:
    r = cliente_ficticio.post("/api/v1/solo-admin", headers=headers(rol))
    assert r.status_code == 403
    assert r.json() == {"detail": SIN_PERMISO}


def test_ac_05_rol_permitido_da_200(cliente_ficticio: TestClient, headers) -> None:
    assert cliente_ficticio.post("/api/v1/solo-admin", headers=headers("admin")).status_code == 200
    assert cliente_ficticio.post("/api/v1/cosas", headers=headers("operario")).status_code == 200


def test_ac_03_ruta_protegida_sin_token_da_401(cliente_ficticio: TestClient) -> None:
    assert cliente_ficticio.post("/api/v1/solo-admin").status_code == 401
    assert (
        cliente_ficticio.post("/api/v1/cosas", headers={"Authorization": "Bearer x"}).status_code
        == 401
    )


# AC-05 / AC-73 / P-07a: matriz de lectura de reportes (A S C: 200, O: 403, sin token: 401).
MATRIZ_REPORTES = [
    (ruta, rol, 403 if rol == "operario" else 200)
    for ruta in ("/api/v1/reportes/disponibilidad", "/api/v1/reportes/reposicion")
    for rol in ROLES
]


@pytest.mark.parametrize(("ruta", "rol", "esperado"), MATRIZ_REPORTES)
def test_ac_05_matriz_reportes_por_rol(client: TestClient, headers, ruta, rol, esperado) -> None:
    assert client.get(ruta, headers=headers(rol)).status_code == esperado


@pytest.mark.parametrize("ruta", ["/api/v1/reportes/disponibilidad", "/api/v1/reportes/reposicion"])
def test_ac_05_reportes_sin_token_da_401(client: TestClient, ruta: str) -> None:
    assert client.get(ruta).status_code == 401


# AC-52 / AC-64 / AC-65: todo lo del layout salvo `GET /almacen/layout` es solo admin (RN-09).
MSG_PUBLICAR = "Solo un administrador puede publicar el layout"
LAYOUT = "/api/v1/almacen/layout"
RUTAS_LAYOUT_ADMIN = [
    ("POST", f"{LAYOUT}/propuesta"),
    ("GET", f"{LAYOUT}/borrador"),
    ("PUT", f"{LAYOUT}/borrador"),
    ("POST", f"{LAYOUT}/borrador/publicar"),
    ("DELETE", f"{LAYOUT}/borrador"),
    ("GET", f"{LAYOUT}/sincronizacion"),
    ("GET", f"{LAYOUT}/versiones"),
    ("GET", f"{LAYOUT}/1"),
]


@pytest.mark.parametrize(("metodo", "ruta"), RUTAS_LAYOUT_ADMIN)
@pytest.mark.parametrize("rol", ["supervisor", "operario", "consulta"])
def test_ac_64_layout_de_admin_da_403_a_los_demas_roles(
    client: TestClient, headers, metodo: str, ruta: str, rol: str
) -> None:
    r = client.request(metodo, ruta, json={}, headers=headers(rol))
    esperado = MSG_PUBLICAR if ruta.endswith("/publicar") and rol != "consulta" else SIN_PERMISO
    assert (r.status_code, r.json()) == (403, {"detail": esperado})


@pytest.mark.parametrize(("metodo", "ruta"), RUTAS_LAYOUT_ADMIN)
def test_ac_64_layout_de_admin_sin_token_da_401(client: TestClient, metodo: str, ruta: str) -> None:
    assert client.request(metodo, ruta, json={}).status_code == 401


@pytest.mark.parametrize(("metodo", "ruta"), RUTAS_LAYOUT_ADMIN)
def test_ac_64_admin_no_recibe_403_en_el_layout(
    client: TestClient, headers, metodo: str, ruta: str
) -> None:
    assert client.request(metodo, ruta, json={}, headers=headers("admin")).status_code != 403


@pytest.mark.parametrize("rol", ROLES)
def test_ac_42_get_layout_publicado_es_para_todos_los_roles(
    client: TestClient, headers, rol: str
) -> None:
    assert client.get(LAYOUT, headers=headers(rol)).status_code == 200
