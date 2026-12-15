from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ErrorNegocio(Exception):
    """Error HTTP con campos extra en el cuerpo (p. ej. `niveles_excedidos`, P-12)."""

    def __init__(self, status_code: int, detail: str, **extra: Any) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.extra = extra


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorNegocio)
    async def _error_negocio(_: Request, exc: ErrorNegocio) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, **exc.extra}
        )
