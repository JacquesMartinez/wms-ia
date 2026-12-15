"""Seed demo (DIR-10): conteos, idempotencia, reglas RN-01/RN-03/RN-05/RN-11 y volumen."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import seed
from app.core.seguridad import verificar_password
from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.producto import Producto
from app.models.usuario import Usuario
from app.models.zona import Zona
from app.seed_catalogo import USUARIOS_DEMO
from app.services import ocupacion_service


def _contar(db: Session, modelo: type) -> int:
    return db.scalar(select(func.count()).select_from(modelo)) or 0


@pytest.fixture
def sembrado(db: Session) -> Session:
    seed.ejecutar(db)
    return db


def test_seed_crea_los_conteos_exactos(sembrado: Session) -> None:
    from app.models.estante import Estante
    from app.models.pasillo import Pasillo

    conteos = [_contar(sembrado, m) for m in (Usuario, Zona, Pasillo, Estante, Nivel, Producto)]
    assert conteos == [4, 3, 6, 18, 54, 60]
    assert _contar(sembrado, Movimiento) >= 400


def test_seed_usuarios_demo_con_su_rol_y_clave_documentada(sembrado: Session) -> None:
    for username, _nombre, rol, password in USUARIOS_DEMO:
        usuario = sembrado.scalar(select(Usuario).where(Usuario.username == username))
        assert usuario is not None and usuario.rol == rol
        assert verificar_password(password, usuario.password_hash)


def test_seed_es_idempotente_dos_corridas(db: Session) -> None:
    seed.ejecutar(db)
    antes = [_contar(db, m) for m in (Usuario, Zona, Nivel, Producto, Movimiento, Inventario)]
    segunda = seed.ejecutar(db)
    despues = [_contar(db, m) for m in (Usuario, Zona, Nivel, Producto, Movimiento, Inventario)]
    assert antes == despues
    assert segunda.creados == {}


def test_seed_no_toca_un_usuario_existente(db: Session) -> None:
    db.add(Usuario(username="admin", nombre="Manual", password_hash="hash-manual", rol="admin"))
    db.commit()
    resumen = seed.ejecutar(db)
    admin = db.scalar(select(Usuario).where(Usuario.username == "admin"))
    assert (admin.nombre, admin.password_hash) == ("Manual", "hash-manual")
    assert any("admin" in aviso for aviso in resumen.avisos)
    assert _contar(db, Usuario) == 4


def test_seed_al_menos_5_productos_bajo_minimo(sembrado: Session) -> None:
    totales = dict(
        sembrado.execute(
            select(Inventario.producto_id, func.sum(Inventario.cantidad)).group_by(
                Inventario.producto_id
            )
        ).all()
    )
    bajos = [
        p
        for p in sembrado.scalars(select(Producto))
        if totales.get(p.id, Decimal(0)) < p.stock_minimo
    ]
    assert len(bajos) >= 5


def test_seed_productos_con_decimales_y_dimensiones(sembrado: Session) -> None:
    productos = list(sembrado.scalars(select(Producto)))
    assert any(p.permite_decimales for p in productos)
    assert all(p.peso_kg > 0 and p.volumen_m3 > 0 and p.unidad_medida for p in productos)


def test_seed_niveles_en_los_tres_colores(sembrado: Session) -> None:
    colores = {c for _, c in _ocupaciones(sembrado)}
    assert colores == {"verde", "amarillo", "rojo"}


def _ocupaciones(db: Session) -> list[tuple[Decimal, str]]:
    cargas = ocupacion_service.cargas_por_nivel(db)
    cero = (Decimal(0), Decimal(0))
    return [
        ocupacion_service.calcular_ocupacion(n, *cargas.get(n.id, cero))
        for n in db.scalars(select(Nivel))
    ]


def test_seed_ningun_nivel_supera_capacidad_ni_hay_stock_negativo(sembrado: Session) -> None:
    assert all(pct <= 100 for pct, _ in _ocupaciones(sembrado))
    assert not sembrado.scalar(select(Inventario.cantidad).where(Inventario.cantidad < 0))


def test_seed_movimientos_en_30_dias_con_usuario_y_origen_o_destino(sembrado: Session) -> None:
    ahora = datetime.now(UTC).replace(tzinfo=None)
    filas = list(sembrado.scalars(select(Movimiento)))
    fechas = [m.fecha.replace(tzinfo=None) for m in filas]
    assert min(fechas) >= ahora - timedelta(days=30) and max(fechas) <= ahora + timedelta(seconds=5)
    assert max(fechas) - min(fechas) > timedelta(days=20)  # repartidos, no todos "ahora"
    assert all(m.usuario_id and (m.origen_nivel_id or m.destino_nivel_id) for m in filas)
    assert {m.tipo for m in filas} == {"ENTRADA", "SALIDA", "TRASLADO"}


def test_seed_inventario_coincide_con_el_historial(sembrado: Session) -> None:
    """El inventario es la suma de los movimientos: se creó por el servicio, no por INSERT."""
    saldo: dict[tuple[int, int], Decimal] = {}
    for m in sembrado.scalars(select(Movimiento)):
        if m.origen_nivel_id:
            clave = (m.producto_id, m.origen_nivel_id)
            saldo[clave] = saldo.get(clave, Decimal(0)) - m.cantidad
        if m.destino_nivel_id:
            clave = (m.producto_id, m.destino_nivel_id)
            saldo[clave] = saldo.get(clave, Decimal(0)) + m.cantidad
    real = {(i.producto_id, i.nivel_id): i.cantidad for i in sembrado.scalars(select(Inventario))}
    assert {k: v for k, v in saldo.items() if v} == {k: v for k, v in real.items() if v}


def test_geometria_demo_dentro_del_almacen_y_sin_solapes() -> None:
    rects = list(seed.geometria_demo().values())
    assert len(rects) == 18
    assert all(0 <= x0 and x1 <= 40 and 0 <= z0 and z1 <= 25 for x0, z0, x1, z1 in rects)
    for i, (ax0, az0, ax1, az1) in enumerate(rects):
        for bx0, bz0, bx1, bz1 in rects[i + 1 :]:
            assert ax1 <= bx0 or bx1 <= ax0 or az1 <= bz0 or bz1 <= az0


def test_volumen_escalado_es_idempotente_y_no_rompe_reglas(db: Session) -> None:
    seed.ejecutar(db, volumen=0.01)
    productos = _contar(db, Producto)
    movimientos = _contar(db, Movimiento)
    assert productos == 60 + 50
    assert movimientos >= 520 + 500
    seed.ejecutar(db, volumen=0.01)
    assert (_contar(db, Producto), _contar(db, Movimiento)) == (productos, movimientos)
    assert not db.scalar(select(Inventario.cantidad).where(Inventario.cantidad < 0))
