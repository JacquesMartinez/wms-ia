"""Seed demo (DIR-10): conteos, idempotencia, reglas RN-01/RN-03/RN-05/RN-11 y volumen."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, update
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


def test_ac_43_layout_inicial_publicado_valido_con_el_100_por_ciento_de_los_niveles(
    sembrado: Session,
) -> None:
    """Reemplaza a la geometría provisional: 18 estantes dentro del almacén, sin solapes (I7)."""
    from app.models.modelo3d import Modelo3D
    from app.schemas.layout import Layout

    fila = sembrado.scalars(select(Modelo3D)).one()
    assert (fila.version, fila.estado, fila.origen, fila.valido) == (
        1,
        "publicado",
        "determinista",
        True,
    )
    assert (fila.errores, fila.advertencias) == ([], [])
    layout = Layout.model_validate(fila.layout)
    assert len(layout.estantes) == 18
    assert sorted(n.nivel_id for e in layout.estantes for n in e.niveles) == sorted(
        sembrado.scalars(select(Nivel.id)).all()
    )


def test_layout_inicial_es_idempotente_y_queda_al_dia(db: Session) -> None:
    from app.models.modelo3d import Modelo3D
    from app.services import layout_service

    seed.ejecutar(db)
    seed.ejecutar(db)
    assert _contar(db, Modelo3D) == 1
    assert layout_service.sincronizacion(db).desactualizado is False


def test_layout_inicial_usa_otro_admin_si_el_demo_no_es_admin(db: Session) -> None:
    from app.models.modelo3d import Modelo3D

    db.add(Usuario(username="admin", nombre="Otro", password_hash="x", rol="operario"))
    db.add(Usuario(username="jefe", nombre="Jefe", password_hash="x", rol="admin"))
    db.commit()
    seed.ejecutar(db)
    jefe = db.scalar(select(Usuario).where(Usuario.username == "jefe"))
    assert db.scalars(select(Modelo3D)).one().publicado_por == jefe.id


def test_layout_inicial_no_se_publica_si_hay_un_borrador(db: Session) -> None:
    from app.models.modelo3d import Modelo3D
    from app.services import layout_service

    seed.ejecutar(db)
    db.execute(update(Modelo3D).values(estado="archivado"))
    db.commit()
    admin = db.scalar(select(Usuario).where(Usuario.username == "admin"))
    layout_service.proponer(db, admin)
    resumen = seed.ejecutar(db)
    assert any("borrador de layout sin publicar" in a for a in resumen.avisos)
    assert [m.estado for m in db.scalars(select(Modelo3D).order_by(Modelo3D.id))] == [
        "archivado",
        "borrador",
    ]


def test_layout_inicial_no_se_publica_si_la_estructura_no_cabe(db: Session) -> None:
    from app.models.almacen import Almacen
    from app.models.modelo3d import Modelo3D

    db.add(
        Almacen(
            id=1, nombre="Chico", largo_m=Decimal(30), ancho_m=Decimal(25), alto_m=Decimal(8),
            entrada_x=Decimal(0), entrada_z=Decimal(12),
        )
    )  # fmt: skip
    db.commit()
    resumen = seed.ejecutar(db)
    assert any("no es válido" in a for a in resumen.avisos)
    assert _contar(db, Modelo3D) == 0


def test_volumen_escalado_es_idempotente_y_no_rompe_reglas(db: Session) -> None:
    seed.ejecutar(db, volumen=0.01)
    productos = _contar(db, Producto)
    movimientos = _contar(db, Movimiento)
    assert productos == 60 + 50
    assert movimientos >= 520 + 500
    seed.ejecutar(db, volumen=0.01)
    assert (_contar(db, Producto), _contar(db, Movimiento)) == (productos, movimientos)
    assert not db.scalar(select(Inventario.cantidad).where(Inventario.cantidad < 0))


# --- Servicio, interrupciones, conflictos y volumen ---


def _estado(db: Session) -> tuple[list, list]:
    inv = sorted((i.producto_id, i.nivel_id, i.cantidad) for i in db.scalars(select(Inventario)))
    movs = sorted(
        (m.producto_id, m.tipo, m.cantidad, m.motivo) for m in db.scalars(select(Movimiento))
    )
    return inv, movs


def test_seed_crea_los_movimientos_por_el_servicio(db: Session, monkeypatch) -> None:
    llamadas = []
    original = seed.movimiento_service.crear

    def espia(*args, **kwargs):  # type: ignore[no-untyped-def]
        llamadas.append(kwargs.get("fecha"))
        return original(*args, **kwargs)

    monkeypatch.setattr(seed.movimiento_service, "crear", espia)
    seed.ejecutar(db)
    assert len(llamadas) == _contar(db, Movimiento) == seed.MOVIMIENTOS_DEMO
    assert all(f is not None for f in llamadas)


def test_seed_retoma_una_corrida_interrumpida_sin_duplicar(db: Session, monkeypatch) -> None:
    original = seed.movimiento_service.crear
    contador = {"n": 0}

    def falla_a_los_100(*args, **kwargs):  # type: ignore[no-untyped-def]
        contador["n"] += 1
        if contador["n"] > 100:
            raise RuntimeError("corte simulado")
        return original(*args, **kwargs)

    monkeypatch.setattr(seed.movimiento_service, "crear", falla_a_los_100)
    with pytest.raises(RuntimeError):
        seed.ejecutar(db)
    assert _contar(db, Movimiento) == 100
    monkeypatch.setattr(seed.movimiento_service, "crear", original)
    resumen = seed.ejecutar(db)
    assert _contar(db, Movimiento) == seed.MOVIMIENTOS_DEMO
    assert resumen.creados["movimientos"] == seed.MOVIMIENTOS_DEMO - 100
    assert any("retomó" in a for a in resumen.avisos)
    # Mismo resultado que una corrida limpia
    limpio = _estado(db)
    assert len({m.motivo for m in db.scalars(select(Movimiento))}) == seed.MOVIMIENTOS_DEMO
    assert limpio[0] and all(c >= 0 for _, _, c in limpio[0])
    assert seed.ejecutar(db).creados == {}


def test_seed_con_movimientos_no_contiguos_falla_con_mensaje_claro(db: Session) -> None:
    seed.ejecutar(db)
    db.execute(
        update(Movimiento)
        .where(Movimiento.motivo.like("Seed demo #00005%"))
        .values(motivo="Seed demo #09999: hueco")  # Core: el ORM bloquea el UPDATE (RN-04)
    )
    db.commit()
    with pytest.raises(seed.ConflictoSeed, match="prefijo"):
        seed.ejecutar(db)


def test_seed_aborta_si_una_zona_tiene_estructura_ajena(db: Session) -> None:
    db.add(Zona(codigo="A", nombre="Zona manual"))
    db.commit()
    with pytest.raises(seed.ConflictoSeed, match="Zona 'A'"):
        seed.ejecutar(db)
    assert _contar(db, Usuario) == 0 and _contar(db, Producto) == 0  # no tocó nada


def test_seed_aborta_si_la_zona_tiene_stock_ajeno(db: Session, crear_nivel, poner_stock) -> None:
    nivel = crear_nivel(zona="A", pasillo="P1", estante="E1", numero=1)
    poner_stock(nivel, 5, sku="MANUAL-1")
    with pytest.raises(seed.ConflictoSeed):
        seed.ejecutar(db)
    assert _contar(db, Usuario) == 0


@pytest.mark.parametrize("cambio", [{"activo": False}, {"nombre": "Otro nombre"}])
def test_seed_aborta_si_un_sku_demo_existe_inactivo_o_distinto(db: Session, cambio: dict) -> None:
    fila = seed._filas_demo()[0]
    db.add(Producto(**{**fila, **cambio}))
    db.commit()
    with pytest.raises(seed.ConflictoSeed, match="AUT-001"):
        seed.ejecutar(db)
    assert _contar(db, Usuario) == 0 and _contar(db, Movimiento) == 0


def test_volumen_avisa_que_es_solo_para_bd_de_rendimiento(db: Session) -> None:
    resumen = seed.ejecutar(db, volumen=0.01)
    assert any("solo para una BD de rendimiento" in a for a in resumen.avisos)
    assert not any("rendimiento" in a for a in seed.ejecutar(db).avisos)
