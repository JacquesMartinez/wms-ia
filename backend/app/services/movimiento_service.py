"""Movimientos de inventario (RN-01..RN-05, RN-12).

Toda escritura va en UNA transacción y bloquea siempre en el mismo orden global
(architecture.md): 1) fila del producto (FOR UPDATE si cambia el stock total: ENTRADA, SALIDA y
AJUSTE; FOR SHARE en TRASLADO, que lo deja igual; así dos movimientos del mismo producto se
serializan y el cruce del umbral RN-06 se detecta una sola vez), 2) filas de inventario y 3) filas de niveles,
cada grupo por id ascendente. `aplicar` no confirma: lo hacen `registrar` y `ajustar` (y, más
adelante, la confirmación de sugerencias, que reutiliza `aplicar` en su propia transacción).
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import ColumnElement, Select, func, or_, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.core import eventos
from app.core.cantidades import validar_cantidad
from app.models.estante import Estante
from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.usuario import Usuario
from app.schemas.comun import Pagina, ProductoRef
from app.schemas.movimientos import (
    AjusteCreate,
    MovimientoCreate,
    MovimientoOut,
    NivelRef,
    UsuarioRef,
)
from app.services import capacidad_service
from app.services.capacidad_service import fmt
from app.services.rutas import rutas_niveles

ACTUALIZAR = {"populate_existing": True}


@contextmanager
def _transaccion(db: Session) -> Iterator[None]:
    """Confirma al salir; ante cualquier error revierte (incluidas filas de inventario creadas)."""
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


# --- Bloqueos y validaciones ---


def _bloquear_producto(db: Session, producto_id: int, *, cambia_total: bool) -> Producto:
    producto = db.scalar(
        select(Producto)
        .where(Producto.id == producto_id)
        .with_for_update(read=not cambia_total)
        .execution_options(**ACTUALIZAR)
    )
    if producto is None:
        raise HTTPException(status_code=404, detail=f"Producto {producto_id} no encontrado")
    return producto


def _asegurar_filas(db: Session, producto_id: int, nivel_ids: list[int]) -> None:
    """Crea en 0 las filas de inventario que falten (sin carrera: ON CONFLICT DO NOTHING)."""
    insertar = postgresql.insert if db.get_bind().dialect.name == "postgresql" else sqlite.insert
    for nivel_id in nivel_ids:
        db.execute(
            insertar(Inventario)
            .values(producto_id=producto_id, nivel_id=nivel_id, cantidad=Decimal(0))
            .on_conflict_do_nothing()
        )


def _bloquear_inventario(
    db: Session, producto_id: int, nivel_ids: list[int]
) -> dict[int, Inventario]:
    filas = db.scalars(
        select(Inventario)
        .where(Inventario.producto_id == producto_id, Inventario.nivel_id.in_(nivel_ids))
        .order_by(Inventario.nivel_id)
        .with_for_update()
        .execution_options(**ACTUALIZAR)
    )
    return {fila.nivel_id: fila for fila in filas}


def _bloquear_niveles(db: Session, nivel_ids: list[int]) -> dict[int, Nivel]:
    """FOR NO KEY UPDATE: serializa RN-03 sin chocar con el FOR KEY SHARE que la FK de
    `inventario` deja en el nivel al insertar (con FOR UPDATE, dos entradas se interbloquean)."""
    filas = db.scalars(
        select(Nivel)
        .where(Nivel.id.in_(nivel_ids))
        .order_by(Nivel.id)
        .with_for_update(key_share=True)
        .execution_options(**ACTUALIZAR)
    )
    return {nivel.id: nivel for nivel in filas}


def _verificar_existen(db: Session, nivel_ids: list[int]) -> None:
    existentes = set(db.scalars(select(Nivel.id).where(Nivel.id.in_(nivel_ids))))
    for nivel_id in nivel_ids:
        if nivel_id not in existentes:
            raise HTTPException(status_code=404, detail=f"Nivel {nivel_id} no encontrado")


def _verificar_activos(
    niveles: dict[int, Nivel], destino_id: int | None, *, estricto: bool
) -> None:
    """Crear: nivel inactivo = 404 (RN-05). Ajuste: solo importa el que recibe stock (400)."""
    for nivel_id, nivel in niveles.items():
        if nivel.activo or (not estricto and nivel_id != destino_id):
            continue
        if estricto:
            raise HTTPException(status_code=404, detail=f"Nivel {nivel_id} no encontrado")
        raise HTTPException(status_code=400, detail=f"El nivel {nivel_id} está inactivo")


def _descontar(inv: Inventario | None, cantidad: Decimal) -> None:
    """RN-01: el stock del nivel de origen nunca queda negativo."""
    disponible = inv.cantidad if inv is not None else Decimal(0)
    if disponible < cantidad:
        raise HTTPException(
            status_code=400,
            detail=(
                "Stock insuficiente en la ubicación de origen: "
                f"disponible {fmt(disponible)}, solicitado {fmt(cantidad)}"
            ),
        )
    if inv is None:  # inalcanzable: disponible 0 < cantidad > 0 ya rechazó arriba
        raise HTTPException(status_code=400, detail="Stock insuficiente en la ubicación de origen")
    inv.cantidad = disponible - cantidad


# --- Núcleo ---


def _mover_saldos(
    db: Session,
    producto: Producto,
    cantidad: Decimal,
    origen_id: int | None,
    destino_id: int | None,
    *,
    estricto: bool,
) -> None:
    """Bloquea inventario y niveles (orden global) y aplica RN-01 y RN-03 sobre el saldo."""
    ids = sorted({n for n in (origen_id, destino_id) if n is not None})
    _verificar_existen(db, ids)
    if destino_id is not None:
        _asegurar_filas(db, producto.id, [destino_id])
    inventario = _bloquear_inventario(db, producto.id, ids)
    niveles = _bloquear_niveles(db, ids)
    _verificar_activos(niveles, destino_id, estricto=estricto)
    if origen_id is not None:
        _descontar(inventario.get(origen_id), cantidad)
    if destino_id is not None:
        capacidad_service.verificar_capacidad(db, destino_id, producto, cantidad)
        inventario[destino_id].cantidad += cantidad


def aplicar(
    db: Session,
    *,
    tipo: str,
    producto: Producto,
    cantidad: Decimal,
    origen_id: int | None,
    destino_id: int | None,
    usuario: Usuario,
    motivo: str | None = None,
    movimiento_ref_id: int | None = None,
    sugerencia_id: int | None = None,
    estricto: bool = True,
    fecha: datetime | None = None,
) -> Movimiento:
    """Valida RN-01/RN-03, mueve el saldo e inserta el movimiento. NO confirma la transacción.

    El producto ya debe estar bloqueado. `estricto=False` es para AJUSTE (inverso del original).
    `fecha` es de uso interno exclusivo del seed (datos demo con historia); la API nunca la pasa
    y los esquemas rechazan `fecha` del cliente (RN-05): por defecto es "ahora" en UTC.
    """
    antes = en_alerta(db, producto)
    _mover_saldos(db, producto, cantidad, origen_id, destino_id, estricto=estricto)
    movimiento = Movimiento(
        tipo=tipo,
        producto_id=producto.id,
        cantidad=cantidad,
        origen_nivel_id=origen_id,
        destino_nivel_id=destino_id,
        usuario_id=usuario.id,  # RN-05: del JWT, nunca del cuerpo
        fecha=fecha or datetime.now(UTC),
        motivo=motivo,
        movimiento_ref_id=movimiento_ref_id,
        sugerencia_id=sugerencia_id,
    )
    db.add(movimiento)
    db.flush()
    despues = en_alerta(db, producto)
    # No persistido: solo para que `_publicar` avise si el producto cruzó el umbral (RN-06).
    movimiento.cruzo_umbral = despues if despues != antes else None  # type: ignore[attr-defined]
    return movimiento


def en_alerta(db: Session, producto: Producto) -> bool:
    """RN-06: producto activo con Σ inventario < stock_minimo (el producto debe estar bloqueado)."""
    total = db.scalar(
        select(func.coalesce(func.sum(Inventario.cantidad), 0)).where(
            Inventario.producto_id == producto.id
        )
    )
    return producto.activo and Decimal(total or 0) < producto.stock_minimo


def _publicar(movimiento: Movimiento) -> None:
    niveles = sorted({n for n in (movimiento.origen_nivel_id, movimiento.destino_nivel_id) if n})
    eventos.publicar("inventario", {"niveles": niveles, "movimiento_id": movimiento.id})
    cruzo = getattr(movimiento, "cruzo_umbral", None)
    if cruzo is not None:  # el estado bajo mínimo cambió, en cualquiera de los dos sentidos
        eventos.publicar(
            "alerta_stock", {"producto_id": movimiento.producto_id, "bajo_minimo": cruzo}
        )


# Piezas que reutiliza `sugerencia_service.confirmar` (misma transacción, mismo orden de bloqueos).
transaccion = _transaccion
bloquear_producto = _bloquear_producto
publicar = _publicar


def crear(
    db: Session, datos: MovimientoCreate, usuario: Usuario, *, fecha: datetime | None = None
) -> Movimiento:
    """ENTRADA, SALIDA o TRASLADO en su propia transacción (sin evento ni relectura).

    `fecha` solo la usa el seed; los routers llaman a `registrar`, que siempre usa "ahora".
    """
    with _transaccion(db):
        producto = _bloquear_producto(db, datos.producto_id, cambia_total=datos.tipo != "TRASLADO")
        if not producto.activo:
            raise HTTPException(
                status_code=404, detail=f"Producto {datos.producto_id} no encontrado"
            )
        validar_cantidad(producto.permite_decimales, datos.cantidad)
        return aplicar(
            db,
            tipo=datos.tipo,
            producto=producto,
            cantidad=datos.cantidad,
            origen_id=getattr(datos, "origen_nivel_id", None),
            destino_id=getattr(datos, "destino_nivel_id", None),
            usuario=usuario,
            motivo=datos.motivo,
            fecha=fecha,
        )


def registrar(db: Session, datos: MovimientoCreate, usuario: Usuario) -> MovimientoOut:
    """ENTRADA, SALIDA o TRASLADO (AC-12..AC-18, AC-57, AC-58)."""
    movimiento = crear(db, datos, usuario)
    _publicar(movimiento)
    return obtener(db, movimiento.id)


def _inverso(original: Movimiento) -> tuple[int | None, int | None]:
    return original.destino_nivel_id, original.origen_nivel_id


def _original_ajustable(db: Session, movimiento_id: int) -> Movimiento:
    original = db.scalar(
        select(Movimiento)
        .where(Movimiento.id == movimiento_id)
        .with_for_update()
        .execution_options(**ACTUALIZAR)
    )
    if original is None:
        raise HTTPException(status_code=404, detail=f"Movimiento {movimiento_id} no encontrado")
    if original.tipo == "AJUSTE":
        raise HTTPException(
            status_code=400, detail="No se puede ajustar un movimiento de tipo AJUSTE"
        )
    previo = db.scalar(select(Movimiento.id).where(Movimiento.movimiento_ref_id == original.id))
    if previo is not None:
        raise HTTPException(
            status_code=409,
            detail=f"El movimiento {original.id} ya fue corregido por el ajuste {previo}",
        )
    return original


def ajustar(
    db: Session, movimiento_id: int, datos: AjusteCreate, usuario: Usuario
) -> MovimientoOut:
    """AJUSTE: inverso total del original, único y no ajustable (RN-12, AC-20, AC-21, AC-61)."""
    existente = db.get(Movimiento, movimiento_id)
    if existente is None:
        raise HTTPException(status_code=404, detail=f"Movimiento {movimiento_id} no encontrado")
    with _transaccion(db):
        # Orden global: primero el producto (id conocido: el original es inmutable).
        producto = _bloquear_producto(
            db, existente.producto_id, cambia_total=existente.tipo != "TRASLADO"
        )
        original = _original_ajustable(db, movimiento_id)
        origen_id, destino_id = _inverso(original)
        if destino_id is not None and not producto.activo:
            raise HTTPException(status_code=400, detail=f"El producto {producto.id} está inactivo")
        movimiento = aplicar(
            db,
            tipo="AJUSTE",
            producto=producto,
            cantidad=original.cantidad,
            origen_id=origen_id,
            destino_id=destino_id,
            usuario=usuario,
            motivo=datos.motivo,
            movimiento_ref_id=original.id,
            estricto=False,
        )
    _publicar(movimiento)
    return obtener(db, movimiento.id)


# --- Lectura ---


def _armar(db: Session, filas: list[tuple[Movimiento, Producto, Usuario]]) -> list[MovimientoOut]:
    niveles = {n for m, _, _ in filas for n in (m.origen_nivel_id, m.destino_nivel_id) if n}
    rutas = rutas_niveles(db, niveles) if niveles else {}
    ids = [m.id for m, _, _ in filas]
    ajustes = (
        dict(
            db.execute(
                select(Movimiento.movimiento_ref_id, Movimiento.id).where(
                    Movimiento.movimiento_ref_id.in_(ids)
                )
            ).all()
        )
        if ids
        else {}
    )

    def ref(nivel_id: int | None) -> NivelRef | None:
        return None if nivel_id is None else NivelRef(id=nivel_id, ruta=rutas[nivel_id])

    return [
        MovimientoOut(
            id=m.id,
            tipo=m.tipo,  # type: ignore[arg-type]
            producto=ProductoRef.model_validate(p),
            cantidad=m.cantidad,
            origen=ref(m.origen_nivel_id),
            destino=ref(m.destino_nivel_id),
            usuario=UsuarioRef.model_validate(u),
            fecha=m.fecha,
            movimiento_ref_id=m.movimiento_ref_id,
            motivo=m.motivo,
            sugerencia_id=m.sugerencia_id,
            ajustado_por_id=ajustes.get(m.id),
        )
        for m, p, u in filas
    ]


_CONSULTA = (
    select(Movimiento, Producto, Usuario)
    .join(Producto, Producto.id == Movimiento.producto_id)
    .join(Usuario, Usuario.id == Movimiento.usuario_id)
)
_ORDEN = (Movimiento.fecha.desc(), Movimiento.id.desc())


def obtener(db: Session, movimiento_id: int) -> MovimientoOut:
    fila = db.execute(_CONSULTA.where(Movimiento.id == movimiento_id)).first()
    if fila is None:
        raise HTTPException(status_code=404, detail=f"Movimiento {movimiento_id} no encontrado")
    return _armar(db, [fila])[0]


def recientes(db: Session, limite: int) -> list[MovimientoOut]:
    """Los últimos movimientos globales (dashboard, AC-25)."""
    filas = db.execute(_CONSULTA.order_by(*_ORDEN).limit(limite)).all()
    return _armar(db, list(filas))


def ultimos_de_nivel(db: Session, nivel_id: int, limite: int) -> list[MovimientoOut]:
    """Últimos movimientos que tocaron el nivel (como origen o destino), AC-47."""
    filas = db.execute(
        _CONSULTA.where(
            or_(Movimiento.origen_nivel_id == nivel_id, Movimiento.destino_nivel_id == nivel_id)
        )
        .order_by(*_ORDEN)
        .limit(limite)
    ).all()
    return _armar(db, list(filas))


def _utc(valor: datetime) -> datetime:
    return valor.replace(tzinfo=UTC) if valor.tzinfo is None else valor.astimezone(UTC)


@dataclass(frozen=True)
class Filtros:
    """Filtros del historial (AC-22); todos se combinan con AND."""

    producto_id: int | None = None
    nivel_id: int | None = None
    zona_id: int | None = None
    usuario_id: int | None = None
    tipo: str | None = None
    desde: datetime | None = None
    hasta: datetime | None = None


def _en_zona(zona_id: int) -> Select[tuple[int]]:
    return (
        select(Nivel.id)
        .join(Estante, Estante.id == Nivel.estante_id)
        .join(Pasillo, Pasillo.id == Estante.pasillo_id)
        .where(Pasillo.zona_id == zona_id)
    )


def _condiciones(f: Filtros) -> list[ColumnElement[bool]]:
    if f.desde is not None and f.hasta is not None and _utc(f.desde) > _utc(f.hasta):
        raise HTTPException(
            status_code=422, detail="La fecha 'desde' no puede ser posterior a 'hasta'"
        )
    o, d = Movimiento.origen_nivel_id, Movimiento.destino_nivel_id
    candidatas = [
        (f.producto_id, lambda v: Movimiento.producto_id == v),
        (f.nivel_id, lambda v: or_(o == v, d == v)),
        (f.zona_id, lambda v: or_(o.in_(_en_zona(v)), d.in_(_en_zona(v)))),
        (f.usuario_id, lambda v: Movimiento.usuario_id == v),
        (f.tipo, lambda v: Movimiento.tipo == v),
        (f.desde, lambda v: Movimiento.fecha >= _utc(v)),
        (f.hasta, lambda v: Movimiento.fecha <= _utc(v)),
    ]
    return [condicion(valor) for valor, condicion in candidatas if valor is not None]


def listar(db: Session, filtros: Filtros, *, pagina: int, tamano: int) -> Pagina[MovimientoOut]:
    """Historial filtrable (AC-22): fecha DESC, id DESC, todos los filtros se combinan con AND."""
    condiciones = _condiciones(filtros)
    total = db.scalar(select(func.count()).select_from(Movimiento).where(*condiciones)) or 0
    filas = db.execute(
        _CONSULTA.where(*condiciones).order_by(*_ORDEN).limit(tamano).offset((pagina - 1) * tamano)
    ).all()
    return Pagina[MovimientoOut](
        items=_armar(db, list(filas)), total=total, pagina=pagina, tamano=tamano
    )
