"""Crea el primer administrador: python -m app.crear_admin <username> <nombre> [--password X].

Si no se pasa --password se pide por consola (sin eco). Falla si el usuario ya existe.
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.seguridad import hashear_password, validar_password
from app.models.usuario import Usuario


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Crea un usuario administrador")
    p.add_argument("username")
    p.add_argument("nombre")
    p.add_argument("--password")
    args = p.parse_args(argv)
    username = args.username.strip().lower()
    password = args.password or getpass.getpass("Contraseña (8 a 72 bytes): ")
    try:
        validar_password(password)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    with SessionLocal() as db:
        if db.scalar(select(Usuario).where(Usuario.username == username)):
            print(f"Ya existe el usuario {username}", file=sys.stderr)
            return 1
        db.add(
            Usuario(
                username=username,
                nombre=args.nombre,
                password_hash=hashear_password(password),
                rol="admin",
            )
        )
        db.commit()
    print(f"Administrador {username} creado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
