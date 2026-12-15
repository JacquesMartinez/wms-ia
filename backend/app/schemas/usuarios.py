import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.seguridad import validar_password

Rol = Literal["admin", "supervisor", "operario", "consulta"]
_USERNAME = re.compile(r"^[a-z0-9._-]{3,50}$")


def _password(valor: str) -> str:
    return validar_password(valor)


class UsuarioCreate(BaseModel):
    username: str
    nombre: str = Field(min_length=1, max_length=120)
    password: str
    rol: Rol

    @field_validator("username")
    @classmethod
    def _username(cls, valor: str) -> str:
        valor = valor.strip().lower()  # el login normaliza igual: Ana == ana
        if not _USERNAME.match(valor):
            raise ValueError("El usuario debe tener 3 a 50 caracteres de [a-z0-9._-]")
        return valor

    _validar_password = field_validator("password")(staticmethod(_password))


class UsuarioUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=120)
    rol: Rol | None = None
    activo: bool | None = None
    password: str | None = None

    @field_validator("password")
    @classmethod
    def _password_opcional(cls, valor: str | None) -> str | None:
        return None if valor is None else validar_password(valor)
