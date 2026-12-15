from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.configuracion import Configuracion
from app.models.usuario import Usuario
from app.schemas.configuracion import ConfiguracionUpdate


def obtener_configuracion(db: Session, *, bloquear: bool = False) -> Configuracion:
    """Fila única de configuración (la migración la crea; aquí se repone si faltara).

    Es la función que usan reportes, layout y rotación para leer los parámetros (P-20).
    """
    consulta = select(Configuracion).where(Configuracion.id == 1)
    fila = db.scalar(consulta.with_for_update() if bloquear else consulta)
    if fila is None:
        fila = Configuracion(id=1)
        db.add(fila)
        db.commit()
        db.refresh(fila)
    return fila


obtener = obtener_configuracion


def actualizar(db: Session, datos: ConfiguracionUpdate, usuario: Usuario) -> Configuracion:
    fila = obtener_configuracion(db, bloquear=True)
    fila.factor_reposicion = datos.factor_reposicion
    fila.ancho_min_pasillo_m = datos.ancho_min_pasillo_m
    fila.ventana_rotacion_dias = datos.ventana_rotacion_dias
    fila.actualizado_en = datetime.now(UTC)
    fila.actualizado_por = usuario.id
    db.commit()
    db.refresh(fila)
    return fila
