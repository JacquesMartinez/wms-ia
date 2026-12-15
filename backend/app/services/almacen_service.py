from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.almacen import Almacen
from app.models.usuario import Usuario
from app.schemas.almacen import AlmacenOut, AlmacenUpdate, EntradaOut


def _salida(almacen: Almacen) -> AlmacenOut:
    return AlmacenOut(
        nombre=almacen.nombre,
        largo_m=almacen.largo_m,
        ancho_m=almacen.ancho_m,
        alto_m=almacen.alto_m,
        entrada=EntradaOut(x=almacen.entrada_x, z=almacen.entrada_z),
    )


def obtener(db: Session) -> AlmacenOut:
    almacen = db.get(Almacen, 1)
    if almacen is None:
        raise HTTPException(status_code=404, detail="El almacén aún no está configurado")
    return _salida(almacen)


def actualizar(db: Session, datos: AlmacenUpdate, usuario: Usuario) -> AlmacenOut:
    """Actualiza la única fila (la crea si no existe). Bloquea la fila mientras se edita."""
    almacen = db.scalar(select(Almacen).where(Almacen.id == 1).with_for_update())
    if almacen is None:
        almacen = Almacen(id=1)
        db.add(almacen)
    almacen.nombre = datos.nombre
    almacen.largo_m = datos.largo_m
    almacen.ancho_m = datos.ancho_m
    almacen.alto_m = datos.alto_m
    almacen.entrada_x = datos.entrada.x
    almacen.entrada_z = datos.entrada.z
    almacen.actualizado_en = datetime.now(UTC)
    almacen.actualizado_por = usuario.id
    db.commit()
    return _salida(almacen)
