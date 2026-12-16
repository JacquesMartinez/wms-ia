"""Chat en lenguaje natural (HU-23, HU-24): AC-38..AC-41 y AC-72. LLM_PROVIDER=mock, sin red."""

import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.models.ia_consulta import IaConsulta
from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.producto import Producto
from app.services import asistente_ia
from app.services.llm import cliente, mock

CHAT = "/api/v1/ia/chat"
ROLES = ["admin", "supervisor", "operario", "consulta"]
PREGUNTA_STOCK = "¿Cuántos filtros de aceite quedan y en qué estante están?"


@pytest.fixture
def filtro(db, crear_nivel, poner_stock):
    nivel = crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="A", pasillo="1", estante="E3")
    producto = poner_stock(nivel, 12, peso_kg=1, sku="FIL-001")
    producto.nombre = "Filtro de aceite"
    producto.stock_minimo = Decimal(20)
    db.commit()
    return producto, nivel


def preguntar(client, headers, pregunta: str, rol: str = "operario", **extra: Any):
    return client.post(CHAT, json={"pregunta": pregunta, **extra}, headers=headers(rol))


def filas(db) -> list[IaConsulta]:
    db.expire_all()
    return list(db.scalars(select(IaConsulta).order_by(IaConsulta.id)))


def llm_falso(monkeypatch, crear: Any) -> list[dict[str, Any]]:
    """Sustituye al proveedor: `crear(**kwargs)` decide la respuesta; devuelve las llamadas."""
    llamadas: list[dict[str, Any]] = []

    def create(**kwargs: Any) -> Any:
        llamadas.append({**kwargs, "messages": list(kwargs["messages"])})
        return crear(**kwargs)

    falso = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(cliente, "get_cliente", lambda: falso)
    return llamadas


# --- AC-38: respuestas con datos reales ---


def test_ac_38_responde_con_cantidad_y_ubicacion_de_la_bd(client, headers, filtro):
    r = preguntar(client, headers, PREGUNTA_STOCK)
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert "12" in cuerpo["respuesta"]
    assert "Zona A › Pasillo 1 › Estante E3 › Nivel 1" in cuerpo["respuesta"]
    nombres = [h["nombre"] for h in cuerpo["herramientas_usadas"]]
    assert nombres == ["buscar_productos", "stock_producto"]  # al menos una llamada MCP
    assert cuerpo["herramientas_usadas"][0]["argumentos"]["texto"] == "filtro de aceite"


def test_ac_38_la_cantidad_sale_de_la_bd_no_del_mock(client, headers, db, filtro):
    producto, nivel = filtro
    db.get(Inventario, (producto.id, nivel.id)).cantidad = Decimal("7.5")
    db.commit()
    respuesta = preguntar(client, headers, PREGUNTA_STOCK).json()["respuesta"]
    assert "7.5" in respuesta
    assert "12" not in respuesta


def test_ac_38_devuelve_los_niveles_para_ver_en_3d(
    client, headers, filtro, crear_nivel, poner_stock
):
    _, nivel = filtro
    otro = crear_nivel(zona="B", estante="E7")
    poner_stock(otro, 3, sku="FIL-001")
    cuerpo = preguntar(client, headers, PREGUNTA_STOCK).json()
    assert cuerpo["nivel_ids"] == [nivel.id, otro.id]


def test_ac_38_pregunta_de_reposicion_usa_productos_bajo_minimo(client, headers, filtro):
    cuerpo = preguntar(client, headers, "¿Qué productos debo reponer esta semana?").json()
    assert [h["nombre"] for h in cuerpo["herramientas_usadas"]] == ["productos_bajo_minimo"]
    assert "Filtro de aceite" in cuerpo["respuesta"]
    assert "28" in cuerpo["respuesta"]  # 20 x 2 - 12, de configuracion.factor_reposicion


def test_ac_38_pregunta_de_zona_mas_llena_usa_ocupacion_almacen(
    client, headers, crear_nivel, poner_stock
):
    poner_stock(crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="A"), 10, sku="A1")
    poner_stock(crear_nivel(capacidad_kg=100, capacidad_m3=1, zona="B"), 80, sku="B1")
    cuerpo = preguntar(client, headers, "¿Qué zona está más llena?").json()
    assert [h["nombre"] for h in cuerpo["herramientas_usadas"]] == ["ocupacion_almacen"]
    assert "zona más llena es B" in cuerpo["respuesta"]
    assert "80" in cuerpo["respuesta"]


def test_ac_38_pregunta_por_sku(client, headers, filtro):
    cuerpo = preguntar(client, headers, "¿Cuánto stock hay de FIL-001?").json()
    assert cuerpo["herramientas_usadas"][0]["argumentos"]["texto"] == "FIL-001"
    assert "12" in cuerpo["respuesta"]


# --- AC-39: sin datos y fallos del LLM ---


def test_ac_39_producto_inexistente_no_inventa_datos(client, headers, filtro):
    cuerpo = preguntar(client, headers, "¿Cuántos tornillos de titanio quedan?").json()
    assert cuerpo["respuesta"].startswith("No encontré")
    assert not re.search(r"\d", cuerpo["respuesta"])
    assert cuerpo["nivel_ids"] == []
    assert [h["nombre"] for h in cuerpo["herramientas_usadas"]] == ["buscar_productos"]


@pytest.mark.parametrize("error", [RuntimeError("proveedor caído"), TimeoutError("timeout")])
def test_ac_39_si_el_llm_falla_da_503_en_espanol_y_se_audita(
    client, headers, db, filtro, monkeypatch, error
):
    def fallar(**_: Any) -> Any:
        raise error

    llm_falso(monkeypatch, fallar)
    r = preguntar(client, headers, PREGUNTA_STOCK)
    assert r.status_code == 503
    assert "no está disponible" in r.json()["detail"]
    [fila] = filas(db)
    assert (fila.estado, fila.respuesta, fila.tipo) == ("error", None, "chat")
    assert type(error).__name__ in fila.error
    assert client.get("/api/v1/salud").status_code == 200  # el resto del sistema sigue operando


def test_ac_39_el_error_guardado_no_contiene_la_api_key(client, headers, db, monkeypatch):
    def fallar(**_: Any) -> Any:
        raise RuntimeError("Incorrect API key provided: sk-or-v1-abcdef1234567890")

    llm_falso(monkeypatch, fallar)
    assert preguntar(client, headers, PREGUNTA_STOCK).status_code == 503
    assert "sk-or" not in filas(db)[0].error


def test_ac_39_el_fallo_conserva_las_herramientas_ya_usadas(
    client, headers, db, filtro, monkeypatch
):
    def create(**kwargs: Any) -> Any:
        if kwargs["messages"][-1]["role"] == "tool":
            raise RuntimeError("se cayó a mitad de camino")
        return mock.decidir(kwargs["messages"])

    llm_falso(monkeypatch, create)
    assert preguntar(client, headers, PREGUNTA_STOCK).status_code == 503
    assert [h["nombre"] for h in filas(db)[0].herramientas] == ["buscar_productos"]


# --- AC-40: todo el acceso al LLM pasa por cliente.py ---


def test_ac_40_solo_cliente_py_importa_el_sdk_del_llm():
    raiz = Path(__file__).resolve().parents[1]
    importan = [
        str(p.relative_to(raiz))
        for carpeta in ("app", "mcp_server")
        for p in (raiz / carpeta).rglob("*.py")
        if re.search(r"^\s*(import|from)\s+openai\b", p.read_text(encoding="utf-8"), re.MULTILINE)
    ]
    assert [Path(p).as_posix() for p in importan] == ["app/services/llm/cliente.py"]


def test_ac_40_el_llm_recibe_temperature_cero_el_prompt_y_solo_herramientas_mcp(
    client, headers, filtro, monkeypatch
):
    llamadas = llm_falso(monkeypatch, lambda **kw: mock.decidir(kw["messages"]))
    preguntar(client, headers, PREGUNTA_STOCK)
    primera = llamadas[0]
    assert primera["temperature"] == 0
    assert primera["messages"][0] == {"role": "system", "content": asistente_ia.PROMPT_SISTEMA}
    nombres = {t["function"]["name"] for t in primera["tools"]}
    assert len(nombres) == 9
    assert not any("sql" in n for n in nombres)


def test_el_historial_viaja_al_llm_en_orden(client, headers, filtro, monkeypatch):
    llamadas = llm_falso(monkeypatch, lambda **kw: mock.decidir(kw["messages"]))
    historial = [
        {"rol": "usuario", "texto": "hola"},
        {"rol": "asistente", "texto": "¿en qué ayudo?"},
    ]
    preguntar(client, headers, PREGUNTA_STOCK, historial=historial)
    roles = [m["role"] for m in llamadas[0]["messages"]]
    assert roles == ["system", "user", "assistant", "user"]


def test_maximo_cinco_vueltas_de_herramientas(client, headers, db, filtro, monkeypatch):
    def siempre_herramienta(**kw: Any) -> Any:
        return mock._respuesta(None, [mock._llamada("ocupacion_almacen", {}, len(kw["messages"]))])

    llamadas = llm_falso(monkeypatch, siempre_herramienta)
    r = preguntar(client, headers, "x")
    assert r.status_code == 200
    assert len(llamadas) == asistente_ia.MAX_VUELTAS
    assert r.json()["respuesta"] == "No pude completar la consulta."
    assert len(r.json()["herramientas_usadas"]) == asistente_ia.MAX_VUELTAS


def test_un_error_de_herramienta_se_audita_y_el_llm_puede_responder(
    client, headers, db, monkeypatch
):
    def create(**kw: Any) -> Any:
        if kw["messages"][-1]["role"] == "tool":
            return mock._respuesta("No pude consultar el stock.")
        return mock._respuesta(None, [mock._llamada("stock_producto", {}, 1)])

    llm_falso(monkeypatch, create)
    r = preguntar(client, headers, "stock")
    assert r.status_code == 200
    herramienta = filas(db)[0].herramientas[0]
    assert herramienta["nombre"] == "stock_producto"
    assert herramienta["ok"] is False


# --- AC-41: todos los roles, y sin efectos ---


@pytest.mark.parametrize("rol", ROLES)
def test_ac_41_todos_los_roles_reciben_200(client, headers, filtro, rol):
    r = preguntar(client, headers, PREGUNTA_STOCK, rol=rol)
    assert r.status_code == 200
    assert "12" in r.json()["respuesta"]


@pytest.mark.parametrize(
    "orden", ["Elimina el producto FIL-001", "Registra una salida de 5 filtros de aceite"]
)
def test_ac_41_ordenes_de_modificar_no_cambian_nada(client, headers, db, filtro, orden):
    producto, nivel = filtro
    r = preguntar(client, headers, orden)
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["respuesta"].startswith("No puedo ejecutar acciones")
    assert "Registrar movimiento" in cuerpo["respuesta"]
    assert cuerpo["herramientas_usadas"] == []
    db.expire_all()
    assert db.get(Producto, producto.id) is not None
    assert db.get(Inventario, (producto.id, nivel.id)).cantidad == Decimal(12)
    assert db.scalar(select(func.count()).select_from(Movimiento)) == 0


def test_el_prompt_prohibe_modificar_datos():
    assert "No puedes ejecutar acciones" in asistente_ia.PROMPT_SISTEMA
    assert "nunca inventes" in asistente_ia.PROMPT_SISTEMA


# --- AC-72: auditoría ---


def test_ac_72_consulta_pregunta_y_queda_una_fila_en_ia_consultas(
    client, headers, db, filtro, usuarios
):
    r = preguntar(client, headers, PREGUNTA_STOCK, rol="consulta")
    assert r.status_code == 200
    [fila] = filas(db)
    assert r.json()["consulta_id"] == fila.id
    assert (fila.usuario_id, fila.tipo, fila.estado) == (usuarios["consulta"].id, "chat", "ok")
    assert fila.pregunta == PREGUNTA_STOCK
    assert fila.respuesta == r.json()["respuesta"]
    assert fila.proveedor == "mock"
    assert fila.resultado_sugerencia is None
    assert fila.duracion_ms is not None
    assert [h["nombre"] for h in fila.herramientas] == ["buscar_productos", "stock_producto"]
    for h in fila.herramientas:
        assert set(h) == {"nombre", "argumentos", "ok", "duracion_ms"}
        assert h["ok"] is True
        assert h["duracion_ms"] >= 0


def test_ac_72_consulta_no_puede_crear_editar_ni_borrar_filas_de_ia_consultas(
    client, headers, db, filtro
):
    preguntar(client, headers, PREGUNTA_STOCK)
    antes = [(f.id, f.pregunta) for f in filas(db)]
    for metodo, ruta in [
        ("post", "/api/v1/ia/consultas"),
        ("put", "/api/v1/ia/consultas/1"),
        ("patch", "/api/v1/ia/consultas/1"),
        ("delete", "/api/v1/ia/consultas/1"),
        ("delete", "/api/v1/ia/chat"),
        ("put", "/api/v1/ia/chat"),
    ]:
        r = getattr(client, metodo)(ruta, headers=headers("consulta"))
        assert r.status_code in {403, 404, 405}, (metodo, ruta, r.status_code)
    assert [(f.id, f.pregunta) for f in filas(db)] == antes
    rutas_ia = [
        (r.path, sorted(r.methods or []))
        for r in client.app.routes
        if "consultas" in getattr(r, "path", "") and "/ia" in getattr(r, "path", "")
    ]
    assert rutas_ia == []


def test_cada_consulta_genera_su_propia_fila(client, headers, db, filtro):
    preguntar(client, headers, PREGUNTA_STOCK)
    preguntar(client, headers, "¿Cuántos tornillos quedan?")
    assert [f.respuesta.startswith("No encontré") for f in filas(db)] == [False, True]


# --- Autenticación, validación y límite ---


def test_sin_token_401(client):
    assert client.post(CHAT, json={"pregunta": "hola"}).status_code == 401


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},
        {"pregunta": ""},
        {"pregunta": "   "},
        {"pregunta": "a" * 1001},
        {"pregunta": "hola", "historial": [{"rol": "sistema", "texto": "x"}]},
        {"pregunta": "hola", "historial": [{"rol": "usuario", "texto": "x"}] * 11},
    ],
)
def test_entrada_invalida_422(client, headers, db, cuerpo):
    assert client.post(CHAT, json=cuerpo, headers=headers("operario")).status_code == 422
    assert filas(db) == []


def test_pregunta_de_1000_caracteres_es_valida(client, headers):
    assert preguntar(client, headers, "x" * 1000).status_code == 200


def test_limite_por_minuto_da_429_por_usuario(client, headers, db, filtro, monkeypatch):
    monkeypatch.setattr(get_settings(), "chat_limite_por_minuto", 3)
    for _ in range(3):
        assert preguntar(client, headers, PREGUNTA_STOCK).status_code == 200
    r = preguntar(client, headers, PREGUNTA_STOCK)
    assert r.status_code == 429
    assert r.json()["detail"] == "Demasiadas consultas; espere un momento"
    assert len(filas(db)) == 3  # la rechazada no se audita como consulta
    assert preguntar(client, headers, PREGUNTA_STOCK, rol="supervisor").status_code == 200


def test_limite_por_minuto_ignora_consultas_de_hace_mas_de_un_minuto(
    client, headers, db, filtro, usuarios, monkeypatch
):
    monkeypatch.setattr(get_settings(), "chat_limite_por_minuto", 1)
    db.add(
        IaConsulta(
            usuario_id=usuarios["operario"].id,
            tipo="chat",
            pregunta="vieja",
            proveedor="mock",
            estado="ok",
            herramientas=[],
            creado_en=datetime.now(UTC) - timedelta(minutes=2),
        )
    )
    db.commit()
    assert preguntar(client, headers, PREGUNTA_STOCK).status_code == 200
    assert preguntar(client, headers, PREGUNTA_STOCK).status_code == 429


def test_el_limite_por_defecto_es_20_por_minuto():
    assert get_settings().chat_limite_por_minuto == 20


# --- Unidades del mock y del cliente ---


@pytest.mark.parametrize(
    ("pregunta", "esperado"),
    [
        ("¿Cuántos filtros de aceite quedan y dónde?", "filtro de aceite"),
        ("¿Cuánto stock hay de FIL-001?", "FIL-001"),
        ("dime las existencias de tornillos", "tornillo"),
        ("¿Qué hay?", ""),
    ],
)
def test_mock_extrae_el_producto_de_la_pregunta(pregunta, esperado):
    assert mock.extraer_producto(pregunta) == esperado


def test_pregunta_sin_producto_pide_aclarar(client, headers):
    assert preguntar(client, headers, "¿Qué hay?").json()["respuesta"] == mock.MSG_SIN_PRODUCTO


def test_cliente_usa_el_proveedor_configurado(monkeypatch):
    ajustes = get_settings()
    assert isinstance(cliente.get_cliente(), mock.ClienteMock)
    monkeypatch.setattr(ajustes, "llm_provider", "ollama")
    assert "11434" in str(cliente.get_cliente().base_url)
    monkeypatch.setattr(ajustes, "llm_provider", "openrouter")
    monkeypatch.setattr(ajustes, "llm_api_key", "clave-de-prueba")
    openrouter = cliente.get_cliente()
    assert "openrouter.ai" in str(openrouter.base_url)
    assert openrouter.default_headers["X-Title"] == "WMS IA"
    assert openrouter.default_headers["HTTP-Referer"] == ajustes.app_url


def test_cliente_rechaza_argumentos_de_herramienta_invalidos(monkeypatch):
    llamada = SimpleNamespace(
        id="1", function=SimpleNamespace(name="stock_producto", arguments="{no es json")
    )
    mensaje = SimpleNamespace(content=None, tool_calls=[llamada])
    llm_falso(monkeypatch, lambda **_: SimpleNamespace(choices=[SimpleNamespace(message=mensaje)]))
    with pytest.raises(cliente.ErrorLLM):
        cliente.completar([{"role": "user", "content": "x"}])


# --- Herramientas inexistentes, argumentos inválidos y errores que no salen al proveedor ---


def _una_herramienta(nombre: str, argumentos: dict[str, Any]) -> tuple[Any, list[dict[str, Any]]]:
    """LLM falso: pide una herramienta y, al recibir el resultado, responde con texto."""
    vistos: list[dict[str, Any]] = []

    def create(**kw: Any) -> Any:
        if kw["messages"][-1]["role"] == "tool":
            vistos.append(kw["messages"][-1])
            return mock._respuesta("No pude consultarlo.")
        return mock._respuesta(None, [mock._llamada(nombre, argumentos, 1)])

    return create, vistos


@pytest.mark.parametrize(
    ("nombre", "argumentos"),
    [
        ("ejecutar_sql", {"sql": "DROP TABLE productos"}),
        ("buscar_productos", {"texto": "x", "limite": "abc"}),
        ("buscar_productos", {"texto": "x" * 101}),
        ("movimientos_recientes", {"tipo": "BORRAR"}),
    ],
)
def test_ac_40_herramienta_inexistente_o_argumentos_invalidos(
    client, headers, db, filtro, monkeypatch, nombre, argumentos
):
    create, vistos = _una_herramienta(nombre, argumentos)
    llm_falso(monkeypatch, create)
    r = preguntar(client, headers, "consulta")
    assert r.status_code == 200
    registro = filas(db)[0].herramientas[0]
    assert registro["nombre"] == nombre
    assert registro["ok"] is False
    assert registro["error"]  # el detalle queda solo en ia_consultas
    assert vistos[0]["content"] == asistente_ia.MSG_HERRAMIENTA  # al LLM, un mensaje genérico
    assert db.scalar(select(func.count()).select_from(Movimiento)) == 0
    assert db.get(Producto, filtro[0].id) is not None


def test_argumentos_json_invalidos_del_llm_dan_503_y_se_auditan(client, headers, db, monkeypatch):
    llamada = SimpleNamespace(
        id="1", function=SimpleNamespace(name="buscar_productos", arguments="{no es json")
    )
    mensaje = SimpleNamespace(content=None, tool_calls=[llamada])
    llm_falso(monkeypatch, lambda **_: SimpleNamespace(choices=[SimpleNamespace(message=mensaje)]))
    r = preguntar(client, headers, "hola")
    assert r.status_code == 503
    assert filas(db)[0].estado == "error"
