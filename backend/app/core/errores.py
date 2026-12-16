import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

MSG_DATOS_INVALIDOS = "Datos inválidos"
MSG_CONFLICTO = "Conflicto con datos existentes"
MSG_MOVIMIENTO_INMUTABLE = "Los movimientos no se pueden modificar ni eliminar; registre un AJUSTE"
MSG_METODO = "Método no permitido"
RUTA_MOVIMIENTOS = "/api/v1/movimientos"
_UBICACIONES_NO_CAMPO = {"body", "query", "path", "header", "cookie"}


class ErrorNegocio(Exception):
    """Error HTTP con campos extra en el cuerpo (p. ej. `niveles_excedidos`, P-12)."""

    def __init__(self, status_code: int, detail: str, **extra: Any) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.extra = extra


def _num(valor: Any) -> str:
    return str(valor).rstrip("0").rstrip(".") if "." in str(valor) else str(valor)


# tipo estándar de Pydantic -> plantilla en español ({x} sale de `ctx`)
_PLANTILLAS: dict[str, str] = {
    "missing": "Este campo es obligatorio",
    "string_too_short": "Debe tener al menos {min_length} caracteres",
    "string_too_long": "Debe tener como máximo {max_length} caracteres",
    "too_short": "Debe tener al menos {min_length} elementos",
    "too_long": "Debe tener como máximo {max_length} elementos",
    "greater_than": "Debe ser mayor que {gt}",
    "greater_than_equal": "Debe ser mayor o igual a {ge}",
    "less_than": "Debe ser menor que {lt}",
    "less_than_equal": "Debe ser menor o igual a {le}",
    "int_parsing": "Debe ser un número entero",
    "int_type": "Debe ser un número entero",
    "int_from_float": "Debe ser un número entero",
    "float_parsing": "Debe ser un número",
    "float_type": "Debe ser un número",
    "decimal_parsing": "Debe ser un número",
    "decimal_type": "Debe ser un número",
    "decimal_max_digits": "Admite como máximo {max_digits} dígitos",
    "decimal_max_places": "Admite como máximo {decimal_places} decimales",
    "decimal_whole_digits": "Admite como máximo {whole_digits} dígitos enteros",
    "bool_parsing": "Debe ser verdadero o falso",
    "bool_type": "Debe ser verdadero o falso",
    "string_type": "Debe ser un texto",
    "enum": "Debe ser uno de: {expected}",
    "literal_error": "Debe ser uno de: {expected}",
    "string_pattern_mismatch": "Tiene un formato no válido",
    "json_invalid": "El cuerpo no es un JSON válido",
    "model_type": "Debe ser un objeto",
    "model_attributes_type": "Debe ser un objeto",
    "dict_type": "Debe ser un objeto",
    "list_type": "Debe ser una lista",
    "extra_forbidden": "Campo no permitido",
    "union_tag_invalid": "Tipo de movimiento no válido: use ENTRADA, SALIDA o TRASLADO",
    "union_tag_not_found": "Este campo es obligatorio",
    "datetime_parsing": "Debe ser una fecha y hora válida",
    "datetime_from_date_parsing": "Debe ser una fecha y hora válida",
    "date_parsing": "Debe ser una fecha válida",
    "date_from_datetime_parsing": "Debe ser una fecha válida",
}


def traducir_error(error: dict[str, Any]) -> str:
    """Mensaje en español: los propios (PydanticCustomError) pasan tal cual."""
    plantilla = _PLANTILLAS.get(error.get("type", ""))
    if plantilla is None:
        mensaje = str(error.get("msg", MSG_DATOS_INVALIDOS))
        return mensaje.removeprefix("Value error, ")
    ctx = {k: _num(v) for k, v in (error.get("ctx") or {}).items()}
    try:
        return plantilla.format(**ctx)
    except KeyError:
        return plantilla.split(" {")[0]


def _campo(loc: tuple[Any, ...]) -> str:
    textos = [p for p in loc if isinstance(p, str) and p not in _UBICACIONES_NO_CAMPO]
    return textos[-1] if textos else ""


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorNegocio)
    async def _error_negocio(_: Request, exc: ErrorNegocio) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail, **exc.extra}
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if exc.status_code != 405:
            return await http_exception_handler(request, exc)
        movimientos = request.url.path.startswith(RUTA_MOVIMIENTOS)  # RN-04, P-06, AC-19
        detalle = MSG_MOVIMIENTO_INMUTABLE if movimientos else MSG_METODO
        return JSONResponse(
            status_code=405, content={"detail": detalle}, headers=dict(exc.headers or {})
        )

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
        errores = [
            {"campo": _campo(tuple(e.get("loc", ()))), "mensaje": traducir_error(e)}
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422, content={"detail": MSG_DATOS_INVALIDOS, "errores": errores}
        )

    @app.exception_handler(IntegrityError)
    async def _integridad(_: Request, exc: IntegrityError) -> JSONResponse:
        # La sesión (get_db) hace rollback al propagarse la excepción.
        logger.warning("IntegrityError no previsto: %s", exc.orig)
        return JSONResponse(status_code=409, content={"detail": MSG_CONFLICTO})
