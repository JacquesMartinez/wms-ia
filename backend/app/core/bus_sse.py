"""Bus de eventos hacia los clientes SSE de `GET /almacen/eventos`.

Se suscribe una sola vez a `app/core/eventos.py`. Los servicios (síncronos) publican desde hilos
del threadpool de FastAPI, así que la entrega al event loop de cada cliente es con
`loop.call_soon_threadsafe`; cada cliente tiene una cola acotada (`TAMANO_COLA`). Si un cliente
no consume y la cola se llena, se cierra su stream: al reconectar pide `GET /almacen/estado`
una vez y se resincroniza (AC-63), así que no se pierde información ni crece la memoria.

IMPORTANTE: el bus es POR PROCESO (memoria local). Hoy hay un solo proceso uvicorn
(`--workers 1`); con varios workers o réplicas un cliente solo vería los eventos publicados en
su mismo proceso y habría que pasar a Redis/NOTIFY de PostgreSQL. El polling de respaldo del
frontend (P-21) NO cubre ese caso: está apagado mientras el SSE siga conectado.
"""

import asyncio
import json
import logging
import threading
from collections.abc import AsyncIterator
from typing import Any

from app.core import eventos

logger = logging.getLogger(__name__)

TAMANO_COLA = 100
INTERVALO_PING = 25.0  # s; menor que cualquier timeout de proxy habitual
EVENTOS_SSE = frozenset({"inventario", "alerta_stock", "layout"})
CERRAR = b""  # centinela: el stream debe terminar


def formatear(evento: str, datos: dict[str, Any]) -> bytes:
    cuerpo = json.dumps(datos, separators=(",", ":"), default=str)
    return f"event: {evento}\ndata: {cuerpo}\n\n".encode()


class ClienteSSE:
    """Un cliente conectado: su loop y su cola (solo se toca desde ese loop)."""

    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.cola: asyncio.Queue[bytes] = asyncio.Queue(maxsize=TAMANO_COLA)

    def _poner(self, mensaje: bytes) -> None:  # corre en el loop del cliente
        try:
            self.cola.put_nowait(mensaje)
        except asyncio.QueueFull:
            logger.warning("Cliente SSE lento: se cierra su stream para que se resincronice")
            while not self.cola.empty():
                self.cola.get_nowait()
            self.cola.put_nowait(CERRAR)


class BusSSE:
    def __init__(self) -> None:
        self._clientes: set[ClienteSSE] = set()
        self._cerrojo = threading.Lock()

    @property
    def conectados(self) -> int:
        with self._cerrojo:
            return len(self._clientes)

    def registrar(self, loop: asyncio.AbstractEventLoop) -> ClienteSSE:
        cliente = ClienteSSE(loop)
        with self._cerrojo:
            self._clientes.add(cliente)
        return cliente

    def quitar(self, cliente: ClienteSSE) -> None:
        with self._cerrojo:
            self._clientes.discard(cliente)

    def entregar(self, evento: str, datos: dict[str, Any]) -> None:
        """Suscriptor de `eventos.publicar`: se puede llamar desde cualquier hilo."""
        if evento not in EVENTOS_SSE:
            return
        mensaje = formatear(evento, datos)
        with self._cerrojo:
            clientes = list(self._clientes)
        for cliente in clientes:
            try:
                cliente.loop.call_soon_threadsafe(cliente._poner, mensaje)
            except RuntimeError:  # el loop del cliente ya se cerró
                self.quitar(cliente)


bus = BusSSE()
eventos.suscribir(bus.entregar)


async def flujo(intervalo_ping: float = INTERVALO_PING) -> AsyncIterator[bytes]:
    """Generador del stream: comentario inicial, eventos y `: ping` cada `intervalo_ping` s.

    No usa sesión de BD. El cliente se registra al empezar y se quita siempre al terminar
    (desconexión, cancelación o cola desbordada).
    """
    cliente = bus.registrar(asyncio.get_running_loop())
    try:
        yield b": conectado\n\n"  # fuerza que las cabeceras salgan de inmediato (nginx incluido)
        while True:
            try:
                mensaje = await asyncio.wait_for(cliente.cola.get(), intervalo_ping)
            except TimeoutError:
                yield b": ping\n\n"
                continue
            if mensaje == CERRAR:
                return
            yield mensaje
    finally:
        bus.quitar(cliente)
