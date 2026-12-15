import logging

import pytest
from pydantic import ValidationError

from app.core.config import JWT_SECRET_POR_DEFECTO, Settings
from app.core.seguridad import validar_password

SECRETO_BUENO = "x" * 40


def _settings(**kw: str) -> Settings:
    return Settings(_env_file=None, **kw)


def test_produccion_rechaza_secreto_por_defecto() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _settings(entorno="produccion", jwt_secret=JWT_SECRET_POR_DEFECTO)


def test_produccion_rechaza_secreto_corto() -> None:
    with pytest.raises(ValidationError, match="32 bytes"):
        _settings(entorno="produccion", jwt_secret="corto")


def test_produccion_acepta_secreto_propio() -> None:
    assert _settings(entorno="produccion", jwt_secret=SECRETO_BUENO).entorno == "produccion"


def test_desarrollo_con_secreto_por_defecto_solo_avisa(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        _settings(entorno="desarrollo", jwt_secret=JWT_SECRET_POR_DEFECTO)
    assert "JWT_SECRET" in caplog.text


def test_entorno_invalido() -> None:
    with pytest.raises(ValidationError):
        _settings(entorno="staging")


def test_password_72_bytes_maximo() -> None:
    assert validar_password("a" * 72)
    with pytest.raises(ValueError, match="72 bytes"):
        validar_password("a" * 73)
    with pytest.raises(ValueError, match="72 bytes"):
        validar_password("ñ" * 37)  # 74 bytes en UTF-8
    with pytest.raises(ValueError, match="al menos 8"):
        validar_password("corta")
