"""CRUD de zonas, pasillos, estantes y niveles (solo admin escribe) y árbol con ocupación."""

from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errores import ErrorNegocio
from app.models.estante import Estante
from app.models.inventario import Inventario
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.zona import Zona
from app.schemas.ubicaciones import (
    ContenidoNivel,
    EstanteArbol,
    EstanteCreate,
    EstanteUpdate,
    NivelArbol,
    NivelCreate,
    NivelDetalle,
    NivelOut,
    NivelUpdate,
    PasilloArbol,
    PasilloCreate,
    PasilloUpdate,
    ProductoRef,
    ZonaArbol,
    ZonaCreate,
    ZonaUpdate,
)
from app.services import ocupacion_service

MSG_CONFLICTO = "Conflicto con datos existentes"


def _cambios(datos: BaseModel, anulables: tuple[str, ...] = ()) -> dict[str, Any]:
    """Campos enviados en un PATCH; un null solo vale en los campos anulables."""
    enviados = datos.model_dump(exclude_unset=True)
    return {k: v for k, v in enviados.items() if v is not None or k in anulables}


def _guardar(db: Session, detalle_duplicado: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=detalle_duplicado) from exc


def _existe(db: Session, consulta: Any) -> bool:
    return db.scalar(consulta.limit(1)) is not None


def _fmt(valor: Decimal) -> str:
    texto = f"{valor:f}"
    return texto.rstrip("0").rstrip(".") if "." in texto else texto


# --- Rutas legibles ---


def rutas_niveles(db: Session, nivel_ids: Iterable[int] | None = None) -> dict[int, str]:
    """`Zona A › Pasillo 1 › Estante E3 › Nivel 2` por nivel, armada por JOIN."""
    consulta = (
        select(Nivel.id, Nivel.numero, Estante.codigo, Pasillo.codigo, Zona.codigo)
        .join(Estante, Estante.id == Nivel.estante_id)
        .join(Pasillo, Pasillo.id == Estante.pasillo_id)
        .join(Zona, Zona.id == Pasillo.zona_id)
    )
    if nivel_ids is not None:
        consulta = consulta.where(Nivel.id.in_(list(nivel_ids)))
    return {
        nid: f"Zona {z} › Pasillo {p} › Estante {e} › Nivel {n}"
        for nid, n, e, p, z in db.execute(consulta)
    }


def _nivel_out(nivel: Nivel, ruta: str) -> NivelOut:
    return NivelOut(
        id=nivel.id,
        estante_id=nivel.estante_id,
        numero=nivel.numero,
        alto_m=nivel.alto_m,
        capacidad_kg=nivel.capacidad_kg,
        capacidad_m3=nivel.capacidad_m3,
        activo=nivel.activo,
        ruta=ruta,
    )


# --- Zonas ---


def listar_zonas(db: Session) -> list[Zona]:
    return list(db.scalars(select(Zona).order_by(Zona.codigo)))


def _zona(db: Session, zona_id: int) -> Zona:
    zona = db.get(Zona, zona_id)
    if zona is None:
        raise HTTPException(status_code=404, detail=f"Zona {zona_id} no encontrada")
    return zona


def crear_zona(db: Session, datos: ZonaCreate) -> Zona:
    zona = Zona(codigo=datos.codigo, nombre=datos.nombre, descripcion=datos.descripcion)
    db.add(zona)
    _guardar(db, f"Ya existe una zona con el código {datos.codigo}")
    return zona


def actualizar_zona(db: Session, zona_id: int, datos: ZonaUpdate) -> Zona:
    zona = _zona(db, zona_id)
    for campo, valor in _cambios(datos, ("descripcion",)).items():
        setattr(zona, campo, valor)
    _guardar(db, f"Ya existe una zona con el código {datos.codigo}")
    return zona


def eliminar_zona(db: Session, zona_id: int) -> None:
    zona = _zona(db, zona_id)
    if _existe(db, select(Pasillo.id).where(Pasillo.zona_id == zona_id)):
        raise HTTPException(status_code=409, detail="La zona tiene pasillos; elimínelos primero")
    db.delete(zona)
    db.commit()


# --- Pasillos ---


def listar_pasillos(db: Session, zona_id: int | None) -> list[Pasillo]:
    consulta = select(Pasillo).order_by(Pasillo.zona_id, Pasillo.codigo)
    if zona_id is not None:
        consulta = consulta.where(Pasillo.zona_id == zona_id)
    return list(db.scalars(consulta))


def _pasillo(db: Session, pasillo_id: int) -> Pasillo:
    pasillo = db.get(Pasillo, pasillo_id)
    if pasillo is None:
        raise HTTPException(status_code=404, detail=f"Pasillo {pasillo_id} no encontrado")
    return pasillo


def crear_pasillo(db: Session, datos: PasilloCreate) -> Pasillo:
    zona = _zona(db, datos.zona_id)  # 404 si el padre no existe (AC-09)
    pasillo = Pasillo(zona_id=zona.id, codigo=datos.codigo, ancho_m=datos.ancho_m)
    db.add(pasillo)
    _guardar(db, f"Ya existe el pasillo {datos.codigo} en la zona {zona.codigo}")
    return pasillo


def actualizar_pasillo(db: Session, pasillo_id: int, datos: PasilloUpdate) -> Pasillo:
    pasillo = _pasillo(db, pasillo_id)
    for campo, valor in _cambios(datos).items():
        setattr(pasillo, campo, valor)
    _guardar(db, f"Ya existe el pasillo {datos.codigo} en esa zona")
    return pasillo


def eliminar_pasillo(db: Session, pasillo_id: int) -> None:
    pasillo = _pasillo(db, pasillo_id)
    if _existe(db, select(Estante.id).where(Estante.pasillo_id == pasillo_id)):
        raise HTTPException(status_code=409, detail="El pasillo tiene estantes; elimínelos primero")
    db.delete(pasillo)
    db.commit()


# --- Estantes ---


def listar_estantes(db: Session, pasillo_id: int | None) -> list[Estante]:
    consulta = select(Estante).order_by(Estante.pasillo_id, Estante.codigo)
    if pasillo_id is not None:
        consulta = consulta.where(Estante.pasillo_id == pasillo_id)
    return list(db.scalars(consulta))


def _estante(db: Session, estante_id: int) -> Estante:
    estante = db.get(Estante, estante_id)
    if estante is None:
        raise HTTPException(status_code=404, detail=f"Estante {estante_id} no encontrado")
    return estante


def crear_estante(db: Session, datos: EstanteCreate) -> Estante:
    pasillo = _pasillo(db, datos.pasillo_id)
    estante = Estante(pasillo_id=pasillo.id, **datos.model_dump(exclude={"pasillo_id"}))
    db.add(estante)
    _guardar(db, f"Ya existe el estante {datos.codigo} en ese pasillo")
    return estante


def actualizar_estante(db: Session, estante_id: int, datos: EstanteUpdate) -> Estante:
    estante = _estante(db, estante_id)
    for campo, valor in _cambios(datos).items():
        setattr(estante, campo, valor)
    _guardar(db, f"Ya existe el estante {datos.codigo} en ese pasillo")
    return estante


def eliminar_estante(db: Session, estante_id: int) -> None:
    estante = _estante(db, estante_id)
    if _existe(db, select(Nivel.id).where(Nivel.estante_id == estante_id)):
        raise HTTPException(status_code=409, detail="El estante tiene niveles; elimínelos primero")
    db.delete(estante)
    db.commit()


# --- Niveles ---


def listar_niveles(db: Session, estante_id: int | None) -> list[NivelOut]:
    consulta = select(Nivel).order_by(Nivel.estante_id, Nivel.numero)
    if estante_id is not None:
        consulta = consulta.where(Nivel.estante_id == estante_id)
    niveles = list(db.scalars(consulta))
    rutas = rutas_niveles(db, [n.id for n in niveles])
    return [_nivel_out(n, rutas[n.id]) for n in niveles]


def _nivel(db: Session, nivel_id: int, *, bloquear: bool = False) -> Nivel:
    consulta = select(Nivel).where(Nivel.id == nivel_id)
    nivel = db.scalar(consulta.with_for_update() if bloquear else consulta)
    if nivel is None:
        raise HTTPException(status_code=404, detail=f"Nivel {nivel_id} no encontrado")
    return nivel


def _salida_nivel(db: Session, nivel: Nivel) -> NivelOut:
    return _nivel_out(nivel, rutas_niveles(db, [nivel.id])[nivel.id])


def crear_nivel(db: Session, datos: NivelCreate) -> NivelOut:
    estante = _estante(db, datos.estante_id)
    nivel = Nivel(estante_id=estante.id, **datos.model_dump(exclude={"estante_id"}))
    db.add(nivel)
    _guardar(db, f"Ya existe el nivel {datos.numero} en ese estante")
    return _salida_nivel(db, nivel)


def _verificar_capacidad(db: Session, nivel: Nivel, cap_kg: Decimal, cap_m3: Decimal) -> None:
    """P-12: la nueva capacidad no puede dejar el nivel por debajo de su carga actual."""
    carga_kg, carga_m3 = ocupacion_service.cargas_por_nivel(db, [nivel.id]).get(
        nivel.id, (ocupacion_service.CERO, ocupacion_service.CERO)
    )
    exceso = None
    if carga_kg > cap_kg:
        exceso = f"{_fmt(carga_kg)} kg de {_fmt(cap_kg)} kg"
    elif carga_m3 > cap_m3:
        exceso = f"{_fmt(carga_m3)} m³ de {_fmt(cap_m3)} m³"
    if exceso:
        ruta = rutas_niveles(db, [nivel.id])[nivel.id]
        raise ErrorNegocio(
            409,
            f"El cambio dejaría el nivel {ruta} por encima de su capacidad: {exceso}",
            niveles_excedidos=[nivel.id],
        )


def actualizar_nivel(db: Session, nivel_id: int, datos: NivelUpdate) -> NivelOut:
    nivel = _nivel(db, nivel_id, bloquear=True)  # FOR UPDATE: serializa con los movimientos
    cambios = _cambios(datos)
    if "capacidad_kg" in cambios or "capacidad_m3" in cambios:
        _verificar_capacidad(
            db,
            nivel,
            cambios.get("capacidad_kg", nivel.capacidad_kg),
            cambios.get("capacidad_m3", nivel.capacidad_m3),
        )
    if cambios.get("activo") is False and _tiene_stock(db, nivel_id):
        raise HTTPException(status_code=409, detail="No se puede desactivar un nivel con stock")
    for campo, valor in cambios.items():
        setattr(nivel, campo, valor)
    db.commit()
    return _salida_nivel(db, nivel)


def _tiene_stock(db: Session, nivel_id: int) -> bool:
    return _existe(
        db,
        select(Inventario.nivel_id).where(Inventario.nivel_id == nivel_id, Inventario.cantidad > 0),
    )


def eliminar_nivel(db: Session, nivel_id: int) -> None:
    nivel = _nivel(db, nivel_id, bloquear=True)
    mensaje = "El nivel tiene movimientos; desactívelo en su lugar"
    if _existe(db, select(Inventario.nivel_id).where(Inventario.nivel_id == nivel_id)):
        raise HTTPException(status_code=409, detail=mensaje)
    try:
        db.delete(nivel)
        db.commit()
    except IntegrityError as exc:  # FK RESTRICT desde movimientos
        db.rollback()
        raise HTTPException(status_code=409, detail=mensaje) from exc


def detalle_nivel(db: Session, nivel_id: int) -> NivelDetalle:
    nivel = _nivel(db, nivel_id)
    carga_kg, carga_m3 = ocupacion_service.cargas_por_nivel(db, [nivel_id]).get(
        nivel_id, (ocupacion_service.CERO, ocupacion_service.CERO)
    )
    pct, color = ocupacion_service.calcular_ocupacion(nivel, carga_kg, carga_m3)
    filas = db.execute(
        select(Producto, Inventario.cantidad)
        .join(Inventario, Inventario.producto_id == Producto.id)
        .where(Inventario.nivel_id == nivel_id, Inventario.cantidad > 0)
        .order_by(Producto.sku)
    )
    return NivelDetalle(
        nivel=_salida_nivel(db, nivel),
        contenido=[
            ContenidoNivel(producto=ProductoRef.model_validate(p), cantidad=c) for p, c in filas
        ],
        carga_kg=carga_kg,
        carga_m3=carga_m3,
        ocupacion_pct=pct,
        color=color,
        ultimos_movimientos=[],  # llegan con el módulo de movimientos
    )


# --- Árbol ---


def arbol(db: Session) -> list[ZonaArbol]:
    """Zona > pasillo > estante > nivel, con carga, % de ocupación y color por nivel."""
    cargas = ocupacion_service.cargas_por_nivel(db)
    rutas = rutas_niveles(db)
    niveles: dict[int, list[NivelArbol]] = {}
    for nivel in db.scalars(select(Nivel).order_by(Nivel.numero)):
        kg, m3 = cargas.get(nivel.id, (ocupacion_service.CERO, ocupacion_service.CERO))
        pct, color = ocupacion_service.calcular_ocupacion(nivel, kg, m3)
        base = _nivel_out(nivel, rutas[nivel.id]).model_dump()
        niveles.setdefault(nivel.estante_id, []).append(
            NivelArbol(**base, carga_kg=kg, carga_m3=m3, ocupacion_pct=pct, color=color)
        )
    estantes: dict[int, list[EstanteArbol]] = {}
    for e in db.scalars(select(Estante).order_by(Estante.codigo)):
        estantes.setdefault(e.pasillo_id, []).append(
            EstanteArbol.model_validate({**_attrs(e), "niveles": niveles.get(e.id, [])})
        )
    pasillos: dict[int, list[PasilloArbol]] = {}
    for p in db.scalars(select(Pasillo).order_by(Pasillo.codigo)):
        pasillos.setdefault(p.zona_id, []).append(
            PasilloArbol.model_validate({**_attrs(p), "estantes": estantes.get(p.id, [])})
        )
    return [
        ZonaArbol.model_validate({**_attrs(z), "pasillos": pasillos.get(z.id, [])})
        for z in db.scalars(select(Zona).order_by(Zona.codigo))
    ]


def _attrs(obj: Any) -> dict[str, Any]:
    return {c.key: getattr(obj, c.key) for c in obj.__table__.columns}
