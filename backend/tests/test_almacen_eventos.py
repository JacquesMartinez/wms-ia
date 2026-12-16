"""GET /almacen/eventos (SSE): autenticación, eventos, ping, limpieza y sesión de BD (AC-48, AC-76)."""

import asyncio
import json
import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core import bus_sse, eventos
from app.core.db import get_db
from app.main import app
from tests.sse_helpers import StreamAbierto, ejecutar

URL = "/api/v1/almacen/eventos"
ROLES = ("admin", "supervisor", "operario", "consulta")


def eventos_del(cuerpo: str) -> list[tuple[str, dict]]:
    return [
        (m.group(1), json.loads(m.group(2)))
        for m in re.finditer(r"event: (\w+)\ndata: (.*)\n\n", cuerpo)
    ]


@pytest.fixture(autouse=True)
def bus_limpio():
    assert bus_sse.bus.conectados == 0
    yield
    assert bus_sse.bus.conectados == 0  # ninguna prueba deja clientes colgados


def test_sin_token_o_token_invalido_es_401(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers={"Authorization": "Bearer x"}).status_code == 401


@pytest.mark.parametrize("rol", ROLES)
def test_los_cuatro_roles_conectan_y_reciben_el_comentario_inicial(
    client: TestClient, headers, rol: str
) -> None:
    async def caso() -> None:
        flujo = await StreamAbierto(URL, headers(rol)).abrir()
        await flujo.esperar_texto(": conectado")
        assert flujo.status == 200
        cab = flujo.cabeceras_respuesta
        assert cab["content-type"].startswith("text/event-stream")
        assert cab["cache-control"] == "no-cache"
        assert cab["x-accel-buffering"] == "no"
        await flujo.cerrar()

    ejecutar(caso())


def test_ac_48_evento_inventario_y_alerta_al_registrar_un_movimiento(
    client: TestClient, headers, crear_nivel, poner_stock
) -> None:
    destino = crear_nivel(estante="E1")
    producto = poner_stock(crear_nivel(estante="E2"), 5, sku="M1")
    producto.stock_minimo = 10  # 5 < 10: bajo mínimo; la entrada lo saca de ahí

    async def caso() -> None:
        flujo = await StreamAbierto(URL, headers("consulta")).abrir()
        await flujo.esperar_texto(": conectado")
        r = await asyncio.to_thread(
            client.post,
            "/api/v1/movimientos",
            json={
                "tipo": "ENTRADA",
                "producto_id": producto.id,
                "cantidad": 10,
                "destino_nivel_id": destino.id,
            },
            headers=headers("operario"),
        )
        assert r.status_code == 201, r.text
        await flujo.esperar_texto("event: alerta_stock")
        recibidos = eventos_del(flujo.cuerpo)
        assert (
            "inventario",
            {"niveles": [destino.id], "movimiento_id": r.json()["id"]},
        ) in recibidos
        assert ("alerta_stock", {"producto_id": producto.id, "bajo_minimo": False}) in recibidos
        await flujo.cerrar()

    ejecutar(caso())


def test_ac_76_evento_layout_al_publicar(
    client: TestClient, headers, estructura_bd: Session
) -> None:
    client.post("/api/v1/almacen/layout/propuesta", json={}, headers=headers("admin"))

    async def caso() -> None:
        flujo = await StreamAbierto(URL, headers("operario")).abrir()
        await flujo.esperar_texto(": conectado")
        r = await asyncio.to_thread(
            client.post, "/api/v1/almacen/layout/borrador/publicar", headers=headers("admin")
        )
        assert r.status_code == 200
        await flujo.esperar_texto("event: layout")
        assert eventos_del(flujo.cuerpo) == [("layout", {"version": r.json()["version"]})]
        await flujo.cerrar()

    ejecutar(caso())


def test_cada_cliente_recibe_el_evento_y_los_eventos_ajenos_no_salen(
    client: TestClient, headers
) -> None:
    async def caso() -> None:
        a = await StreamAbierto(URL, headers("admin")).abrir()
        b = await StreamAbierto(URL, headers("consulta")).abrir()
        await a.esperar_texto(": conectado")
        await b.esperar_texto(": conectado")
        assert bus_sse.bus.conectados == 2
        await asyncio.to_thread(eventos.publicar, "algo_interno", {"x": 1})
        await asyncio.to_thread(eventos.publicar, "layout", {"version": 7})
        for flujo in (a, b):
            await flujo.esperar_texto("event: layout")
            assert eventos_del(flujo.cuerpo) == [("layout", {"version": 7})]
        await a.cerrar()
        await b.cerrar()

    ejecutar(caso())


def test_al_desconectar_el_cliente_se_quita_del_bus(client: TestClient, headers) -> None:
    async def caso() -> None:
        flujo = await StreamAbierto(URL, headers("admin")).abrir()
        await flujo.esperar_texto(": conectado")
        assert bus_sse.bus.conectados == 1
        await flujo.cerrar()
        assert flujo.terminado
        assert bus_sse.bus.conectados == 0
        # publicar sin clientes no falla
        await asyncio.to_thread(eventos.publicar, "layout", {"version": 1})

    ejecutar(caso())


def test_el_generador_limpia_al_cerrarse_aunque_no_haya_leido_eventos() -> None:
    async def caso() -> None:
        gen = bus_sse.flujo()
        assert await anext(gen) == b": conectado\n\n"
        assert bus_sse.bus.conectados == 1
        await gen.aclose()
        assert bus_sse.bus.conectados == 0

    ejecutar(caso())


def test_ping_periodico() -> None:
    async def caso() -> None:
        gen = bus_sse.flujo(intervalo_ping=0.05)
        assert await anext(gen) == b": conectado\n\n"
        assert await anext(gen) == b": ping\n\n"
        assert await anext(gen) == b": ping\n\n"
        await gen.aclose()

    ejecutar(caso())


def test_el_intervalo_de_ping_es_de_25_segundos() -> None:
    assert bus_sse.INTERVALO_PING == 25


def test_publicar_desde_un_hilo_llega_al_event_loop() -> None:
    async def caso() -> None:
        gen = bus_sse.flujo()
        await anext(gen)
        await asyncio.to_thread(
            eventos.publicar, "alerta_stock", {"producto_id": 5, "bajo_minimo": True}
        )
        mensaje = await asyncio.wait_for(anext(gen), 5)
        assert mensaje == b'event: alerta_stock\ndata: {"producto_id":5,"bajo_minimo":true}\n\n'
        await gen.aclose()

    ejecutar(caso())


def test_cola_acotada_un_cliente_lento_se_cierra_para_resincronizar() -> None:
    async def caso() -> None:
        gen = bus_sse.flujo()
        await anext(gen)
        exceso = bus_sse.TAMANO_COLA + 20
        await asyncio.to_thread(
            lambda: [
                eventos.publicar("inventario", {"niveles": [i], "movimiento_id": i})
                for i in range(exceso)
            ]
        )
        await asyncio.sleep(0.05)  # deja correr los call_soon_threadsafe pendientes
        restantes = [m async for m in gen]  # el stream termina solo: no se acumula sin límite
        assert len(restantes) < bus_sse.TAMANO_COLA
        assert bus_sse.bus.conectados == 0

    ejecutar(caso())


def test_un_loop_cerrado_no_rompe_a_los_demas() -> None:
    loop = asyncio.new_event_loop()
    cliente = bus_sse.bus.registrar(loop)
    loop.close()
    try:
        eventos.publicar("layout", {"version": 1})  # no lanza
        assert bus_sse.bus.conectados == 0
    finally:
        bus_sse.bus.quitar(cliente)


def test_stream_no_retiene_la_sesion_de_bd(client: TestClient, headers, db: Session) -> None:
    """Mientras el stream está abierto, la sesión de las dependencias ya se cerró.

    Detecta una actualización de FastAPI que cierre las dependencias con `yield` después de la
    respuesta (>= 0.118): ahí cada SSE abierto retendría una conexión del pool.
    """
    estado = {"abiertas": 0, "cerradas": 0}

    def get_db_contado():
        estado["abiertas"] += 1
        try:
            yield db
        finally:
            estado["cerradas"] += 1

    app.dependency_overrides[get_db] = get_db_contado

    async def caso() -> None:
        flujo = await StreamAbierto(URL, headers("admin")).abrir()
        await flujo.esperar_texto(": conectado")
        assert estado["abiertas"] >= 1
        assert estado["cerradas"] == estado["abiertas"]  # nada abierto durante el stream
        await flujo.cerrar()

    ejecutar(caso())
