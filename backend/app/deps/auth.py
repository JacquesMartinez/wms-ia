from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.seguridad import decodificar_token
from app.models.usuario import Usuario

MSG_NO_AUTENTICADO = "No autenticado"
MSG_SIN_PERMISO = "No tiene permisos para realizar esta acción"
METODOS_ESCRITURA = {"POST", "PUT", "PATCH", "DELETE"}
# Lista blanca de RN-08: escrituras que el rol consulta sí puede hacer.
LISTA_BLANCA_CONSULTA = {("POST", "/api/v1/auth/login"), ("POST", "/api/v1/ia/chat")}

_esquema = HTTPBearer(auto_error=False)


def _usuario_desde_token(db: Session, token: str) -> Usuario | None:
    try:
        usuario_id = int(decodificar_token(token)["sub"])
    except (jwt.PyJWTError, ValueError):
        return None
    usuario = db.get(Usuario, usuario_id)  # el rol efectivo es el de la BD
    return usuario if usuario is not None and usuario.activo else None


def get_current_user(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_esquema),
    db: Session = Depends(get_db),
) -> Usuario:
    usuario = None
    if credenciales is not None:
        usuario = _usuario_desde_token(db, credenciales.credentials)
    if usuario is None:
        raise HTTPException(
            status_code=401, detail=MSG_NO_AUTENTICADO, headers={"WWW-Authenticate": "Bearer"}
        )
    return usuario


def require_roles(*roles: str) -> Callable[..., Usuario]:
    def dependencia(usuario: Usuario = Depends(get_current_user)) -> Usuario:
        if usuario.rol not in roles:
            raise HTTPException(status_code=403, detail=MSG_SIN_PERMISO)
        return usuario

    return dependencia


def bloquear_escritura_consulta(
    request: Request,
    credenciales: HTTPAuthorizationCredentials | None = Depends(_esquema),
    db: Session = Depends(get_db),
) -> None:
    """Guardia global de RN-08. Sin token válido no decide: el 401 lo da cada endpoint."""
    if request.method not in METODOS_ESCRITURA:
        return
    if (request.method, request.url.path.rstrip("/")) in LISTA_BLANCA_CONSULTA:
        return
    if credenciales is None:
        return
    usuario = _usuario_desde_token(db, credenciales.credentials)
    if usuario is not None and usuario.rol == "consulta":
        raise HTTPException(status_code=403, detail=MSG_SIN_PERMISO)
