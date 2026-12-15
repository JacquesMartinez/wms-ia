from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.seguridad import hashear_password
from app.models.usuario import Usuario
from app.schemas.auth import UsuarioOut
from app.schemas.comun import Pagina
from app.schemas.usuarios import UsuarioCreate, UsuarioUpdate

MSG_ULTIMO_ADMIN = "No puede desactivar ni quitar el rol al último administrador activo"
MSG_CONCURRENCIA = "Conflicto de concurrencia al editar usuarios; intente de nuevo"
MSG_DUPLICADO = "Ya existe un usuario con ese nombre de usuario"


def listar(
    db: Session, rol: str | None, activo: bool | None, pagina: int, tamano: int
) -> Pagina[UsuarioOut]:
    filtros = []
    if rol is not None:
        filtros.append(Usuario.rol == rol)
    if activo is not None:
        filtros.append(Usuario.activo == activo)
    total = db.scalar(select(func.count()).select_from(Usuario).where(*filtros)) or 0
    items = db.scalars(
        select(Usuario)
        .where(*filtros)
        .order_by(Usuario.id)
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return Pagina[UsuarioOut](
        items=[UsuarioOut.model_validate(u) for u in items],
        total=total,
        pagina=pagina,
        tamano=tamano,
    )


def obtener(db: Session, usuario_id: int, *, bloquear: bool = False) -> Usuario:
    consulta = select(Usuario).where(Usuario.id == usuario_id)
    usuario = db.scalar(consulta.with_for_update() if bloquear else consulta)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return usuario


def crear(db: Session, datos: UsuarioCreate) -> Usuario:
    if db.scalar(select(Usuario.id).where(Usuario.username == datos.username)) is not None:
        raise HTTPException(status_code=409, detail=MSG_DUPLICADO)
    usuario = Usuario(
        username=datos.username,
        nombre=datos.nombre.strip(),
        password_hash=hashear_password(datos.password),
        rol=datos.rol,
    )
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError:  # carrera con otra alta del mismo username
        db.rollback()
        raise HTTPException(status_code=409, detail=MSG_DUPLICADO) from None
    return usuario


def _es_admin_activo(usuario: Usuario) -> bool:
    return usuario.rol == "admin" and usuario.activo


def _bloquear_admins_activos(db: Session) -> list[int]:
    """Bloquea TODOS los admins activos en orden de id: orden único => sin deadlock entre edits."""
    return list(
        db.scalars(
            select(Usuario.id)
            .where(Usuario.rol == "admin", Usuario.activo.is_(True))
            .order_by(Usuario.id)
            .with_for_update()
        ).all()
    )


def _validar_ultimo_admin(usuario: Usuario, datos: UsuarioUpdate, admins: list[int]) -> None:
    rol = datos.rol if datos.rol is not None else usuario.rol
    activo = datos.activo if datos.activo is not None else usuario.activo
    if not _es_admin_activo(usuario) or (rol == "admin" and activo):
        return
    if not [i for i in admins if i != usuario.id]:
        raise HTTPException(status_code=409, detail=MSG_ULTIMO_ADMIN)


def actualizar(db: Session, usuario_id: int, datos: UsuarioUpdate) -> Usuario:
    try:
        admins = _bloquear_admins_activos(db)  # primero los admins, luego la fila editada
        usuario = obtener(db, usuario_id, bloquear=True)
        _validar_ultimo_admin(usuario, datos, admins)
        if datos.nombre is not None:
            usuario.nombre = datos.nombre.strip()
        if datos.rol is not None:
            usuario.rol = datos.rol
        if datos.activo is not None:
            usuario.activo = datos.activo
        if datos.password is not None:
            usuario.password_hash = hashear_password(datos.password)
        usuario.actualizado_en = func.now()
        db.commit()
    except OperationalError:  # deadlock o fallo de serialización
        db.rollback()
        raise HTTPException(status_code=409, detail=MSG_CONCURRENCIA) from None
    db.refresh(usuario)
    return usuario
