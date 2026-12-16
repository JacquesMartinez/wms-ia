"""Cliente ASGI mínimo para streams infinitos (el TestClient espera a que terminen y se cuelga)."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from app.main import app

LIMITE_S = 10.0  # tope de cada espera: una prueba rota falla en vez de colgarse


class StreamAbierto:
    """GET a una ruta SSE ejecutada directamente contra la app ASGI."""

    def __init__(self, ruta: str, cabeceras: dict[str, str] | None = None) -> None:
        self.ruta = ruta
        self.cabeceras = cabeceras or {}
        self.mensajes: list[dict[str, Any]] = []
        self.terminado = False
        self._desconectar = asyncio.Event()
        self._llego = asyncio.Event()
        self._tarea: asyncio.Task[None] | None = None

    @property
    def status(self) -> int:
        return next(m["status"] for m in self.mensajes if m["type"] == "http.response.start")

    @property
    def cabeceras_respuesta(self) -> dict[str, str]:
        inicio = next(m for m in self.mensajes if m["type"] == "http.response.start")
        return {k.decode().lower(): v.decode() for k, v in inicio["headers"]}

    @property
    def cuerpo(self) -> str:
        return b"".join(m.get("body", b"") for m in self.mensajes).decode()

    async def abrir(self) -> "StreamAbierto":
        self._tarea = asyncio.create_task(self._ejecutar())
        await self.esperar(lambda: any(m["type"] == "http.response.start" for m in self.mensajes))
        return self

    async def _ejecutar(self) -> None:
        peticion_enviada = False

        async def receive() -> dict[str, Any]:
            nonlocal peticion_enviada
            if not peticion_enviada:
                peticion_enviada = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await self._desconectar.wait()
            return {"type": "http.disconnect"}

        async def send(mensaje: dict[str, Any]) -> None:
            self.mensajes.append(mensaje)
            self._llego.set()

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": self.ruta,
            "raw_path": self.ruta.encode(),
            "root_path": "",
            "query_string": b"",
            "headers": [(k.lower().encode(), v.encode()) for k, v in self.cabeceras.items()],
            "client": ("127.0.0.1", 50000),
            "server": ("testserver", 80),
        }
        try:
            await app(scope, receive, send)
        finally:
            self.terminado = True
            self._llego.set()

    async def esperar(self, condicion: Callable[[], bool], limite: float = LIMITE_S) -> None:
        async def _bucle() -> None:
            while not condicion():
                self._llego.clear()
                await self._llego.wait()

        await asyncio.wait_for(_bucle(), limite)

    async def esperar_texto(self, texto: str, limite: float = LIMITE_S) -> None:
        await self.esperar(lambda: texto in self.cuerpo, limite)

    async def cerrar(self) -> None:
        """Simula la desconexión del cliente y espera a que la app termine."""
        self._desconectar.set()
        assert self._tarea is not None
        await asyncio.wait_for(self._tarea, LIMITE_S)


def ejecutar(corrutina: Awaitable[Any]) -> Any:
    async def _con_limite() -> Any:
        return await asyncio.wait_for(corrutina, 3 * LIMITE_S)  # type: ignore[arg-type]

    return asyncio.run(_con_limite())
