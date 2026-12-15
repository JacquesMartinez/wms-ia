from datetime import UTC, datetime, timedelta

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

ALGORITMO = "HS256"
_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
# Hash de relleno para igualar el tiempo de respuesta cuando el usuario no existe.
HASH_RELLENO = _pwd.hash("relleno-no-valido")


def validar_password(password: str) -> str:
    """Valida largo 8..72 bytes (bcrypt trunca a 72). Lanza ValueError con mensaje en español."""
    n = len(password.encode())
    if n < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres")
    if n > 72:
        raise ValueError("La contraseña no puede superar 72 bytes")
    return password


def hashear_password(password: str) -> str:
    return _pwd.hash(password)


def verificar_password(password: str, password_hash: str) -> bool:
    return _pwd.verify(password, password_hash)


def crear_token(usuario_id: int, rol: str) -> tuple[str, int]:
    """Devuelve (jwt, segundos de vida)."""
    settings = get_settings()
    ahora = datetime.now(UTC)
    segundos = settings.jwt_expira_min * 60
    claims = {
        "sub": str(usuario_id),
        "rol": rol,
        "iat": ahora,
        "exp": ahora + timedelta(seconds=segundos),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITMO), segundos


def decodificar_token(token: str) -> dict:
    """Lanza jwt.PyJWTError si la firma es mala, está vencido o le faltan claims."""
    return jwt.decode(
        token,
        get_settings().jwt_secret,
        algorithms=[ALGORITMO],
        options={"require": ["sub", "exp"]},
    )
