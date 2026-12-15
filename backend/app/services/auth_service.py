from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.seguridad import HASH_RELLENO, crear_token, verificar_password
from app.models.usuario import Usuario
from app.schemas.auth import LoginIn, TokenOut, UsuarioOut

MSG_CREDENCIALES = "Usuario o contraseña incorrectos"


def login(db: Session, datos: LoginIn) -> TokenOut:
    """Valida credenciales; mismo 401 para usuario inexistente, clave mala o inactivo (AC-02)."""
    usuario = db.scalar(select(Usuario).where(Usuario.username == datos.username.strip().lower()))
    clave_ok = verificar_password(
        datos.password, usuario.password_hash if usuario else HASH_RELLENO
    )
    if usuario is None or not clave_ok or not usuario.activo:
        raise HTTPException(status_code=401, detail=MSG_CREDENCIALES)
    token, expira_en = crear_token(usuario.id, usuario.rol)
    return TokenOut(
        access_token=token, expira_en=expira_en, usuario=UsuarioOut.model_validate(usuario)
    )
