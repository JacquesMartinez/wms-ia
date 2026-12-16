"""Concurrencia real de movimientos (RN-01, RN-03, RN-12) contra PostgreSQL.

SQLite ignora SELECT ... FOR UPDATE, así que estas pruebas solo valen en PostgreSQL: se saltan si no
existe TEST_PG_URL (BD de pruebas separada y desechable, p. ej.
postgresql+psycopg://wms:...@localhost:5432/wms_test). Cada petición usa su propia sesión y su
propio TestClient en un hilo; una barrera las lanza a la vez.
"""

import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_db
from app.core.seguridad import crear_token, hashear_password
from app.main import app
from app.models.estante import Estante
from app.models.ia_consulta import IaConsulta
from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.sugerencia import SugerenciaUbicacion
from app.models.usuario import Usuario
from app.models.zona import Zona
from app.services import movimiento_service

PG_URL = os.environ.get("TEST_PG_URL")
pytestmark = pytest.mark.skipif(not PG_URL, reason="define TEST_PG_URL para probar en PostgreSQL")

M = "/api/v1/movimientos"
RAIZ_BACKEND = Path(__file__).resolve().parents[1]


def _reiniciar_esquema(engine: Engine) -> None:
    with engine.begin() as conexion:
        conexion.execute(text("DROP SCHEMA public CASCADE"))
        conexion.execute(text("CREATE SCHEMA public"))


@pytest.fixture
def pg() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(PG_URL, pool_size=10)  # type: ignore[arg-type]
    _reiniciar_esquema(engine)
    # El esquema sale de las migraciones (incluye el trigger de inmutabilidad), no de create_all.
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=RAIZ_BACKEND,
        env={**os.environ, "DATABASE_URL": PG_URL or ""},
        check=True,
        capture_output=True,
    )
    fabrica = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)

    def _get_db() -> Iterator[Session]:
        sesion = fabrica()
        try:
            yield sesion
        except Exception:
            sesion.rollback()
            raise
        finally:
            sesion.close()

    app.dependency_overrides[get_db] = _get_db
    yield fabrica
    app.dependency_overrides.clear()
    _reiniciar_esquema(engine)
    engine.dispose()


class Escenario:
    def __init__(self, fabrica: sessionmaker[Session]) -> None:
        self.fabrica = fabrica
        with fabrica() as db:
            admin = Usuario(
                username="admin", nombre="Admin", password_hash=hashear_password("x"), rol="admin"
            )
            zona = Zona(codigo="A", nombre="Zona A")
            db.add_all([admin, zona])
            db.flush()
            pasillo = Pasillo(zona_id=zona.id, codigo="1")
            db.add(pasillo)
            db.flush()
            estante = Estante(pasillo_id=pasillo.id, codigo="E1", largo_m=2, fondo_m=1, alto_m=3)
            db.add(estante)
            db.flush()
            self.estante_id = estante.id
            self.token = crear_token(admin.id, "admin")[0]
            db.commit()

    def nivel(self, numero: int, capacidad_kg: int = 1000) -> int:
        with self.fabrica() as db:
            nivel = Nivel(
                estante_id=self.estante_id,
                numero=numero,
                alto_m=1,
                capacidad_kg=capacidad_kg,
                capacidad_m3=10,
            )
            db.add(nivel)
            db.commit()
            return nivel.id

    def producto(self, sku: str, peso_kg: int = 1) -> int:
        with self.fabrica() as db:
            p = Producto(
                sku=sku, nombre=sku, categoria="G", largo_m=0.1, ancho_m=0.1, alto_m=0.1,
                peso_kg=peso_kg,
            )  # fmt: skip
            db.add(p)
            db.commit()
            return p.id

    def stock(self, producto_id: int, nivel_id: int, cantidad: int) -> None:
        with self.fabrica() as db:
            db.add(Inventario(producto_id=producto_id, nivel_id=nivel_id, cantidad=cantidad))
            db.commit()

    def cantidad(self, producto_id: int, nivel_id: int) -> Decimal:
        with self.fabrica() as db:
            fila = db.get(Inventario, (producto_id, nivel_id))
            return Decimal(0) if fila is None else fila.cantidad

    def sugerencia(self, producto_id: int, niveles: list[int], cantidad: int = 5) -> int:
        """Sugerencia pendiente con su consulta de IA (como la deja `sugerir`)."""
        with self.fabrica() as db:
            uid = db.scalar(select(Usuario.id))
            consulta = IaConsulta(
                usuario_id=uid, tipo="sugerencia", pregunta="x", proveedor="mock",
                estado="ok", resultado_sugerencia="pendiente",
            )  # fmt: skip
            db.add(consulta)
            db.flush()
            sug = SugerenciaUbicacion(
                producto_id=producto_id, cantidad=cantidad, usuario_id=uid, fuente="llm",
                ia_consulta_id=consulta.id,
                propuestas=[
                    {"nivel_id": n, "ruta": "r", "orden": i, "justificacion": "j",
                     "ocupacion_resultante_pct": 1.0}
                    for i, n in enumerate(niveles, 1)
                ],
            )  # fmt: skip
            db.add(sug)
            db.commit()
            return sug.id

    def estado_sugerencia(self, sugerencia_id: int) -> tuple[str, str | None]:
        with self.fabrica() as db:
            s = db.get(SugerenciaUbicacion, sugerencia_id)
            c = db.get(IaConsulta, s.ia_consulta_id)
            return s.estado, c.resultado_sugerencia

    def movimientos(self) -> int:
        with self.fabrica() as db:
            return db.scalar(select(func.count()).select_from(Movimiento)) or 0

    def en_paralelo(self, peticiones: list[tuple[str, dict]]) -> list[tuple[int, dict]]:
        """Lanza las peticiones a la vez (barrera) y devuelve (status, cuerpo) en el mismo orden."""
        barrera = threading.Barrier(len(peticiones))
        resultados: list[tuple[int, dict] | None] = [None] * len(peticiones)

        def trabajo(i: int, ruta: str, cuerpo: dict) -> None:
            with TestClient(app) as cliente:
                barrera.wait(timeout=30)
                r = cliente.post(
                    ruta, json=cuerpo, headers={"Authorization": f"Bearer {self.token}"}
                )
                resultados[i] = (r.status_code, r.json())

        hilos = [
            threading.Thread(target=trabajo, args=(i, ruta, cuerpo))
            for i, (ruta, cuerpo) in enumerate(peticiones)
        ]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(timeout=60)
        assert all(r is not None for r in resultados), "un hilo no terminó (¿interbloqueo?)"
        return resultados  # type: ignore[return-value]


@pytest.fixture
def esc(pg: sessionmaker[Session]) -> Escenario:
    return Escenario(pg)


def _salida(p: int, n: int, cantidad: int) -> tuple[str, dict]:
    return M, {"tipo": "SALIDA", "producto_id": p, "cantidad": cantidad, "origen_nivel_id": n}


def _entrada(p: int, n: int, cantidad: int) -> tuple[str, dict]:
    return M, {"tipo": "ENTRADA", "producto_id": p, "cantidad": cantidad, "destino_nivel_id": n}


def test_dos_salidas_simultaneas_del_mismo_stock_solo_una_pasa(esc: Escenario) -> None:
    p, n = esc.producto("P"), esc.nivel(1)
    esc.stock(p, n, 10)
    res = esc.en_paralelo([_salida(p, n, 7), _salida(p, n, 7)])
    assert sorted(s for s, _ in res) == [201, 400]
    assert "Stock insuficiente" in next(c["detail"] for s, c in res if s == 400)
    assert esc.cantidad(p, n) == 3 and esc.movimientos() == 1


def test_muchas_salidas_simultaneas_nunca_dejan_stock_negativo(esc: Escenario) -> None:
    p, n = esc.producto("P"), esc.nivel(1)
    esc.stock(p, n, 10)
    res = esc.en_paralelo([_salida(p, n, 3)] * 6)
    exitos = sum(1 for s, _ in res if s == 201)
    assert exitos == 3 and sum(1 for s, _ in res if s == 400) == 3
    assert esc.cantidad(p, n) == 1 and esc.movimientos() == 3


def test_dos_entradas_de_productos_distintos_no_superan_juntas_la_capacidad(
    esc: Escenario,
) -> None:
    n = esc.nivel(1, capacidad_kg=10)
    a, b = esc.producto("A", peso_kg=1), esc.producto("B", peso_kg=1)
    res = esc.en_paralelo([_entrada(a, n, 6), _entrada(b, n, 6)])
    assert sorted(s for s, _ in res) == [201, 400]
    assert "Capacidad excedida" in next(c["detail"] for s, c in res if s == 400)
    assert esc.cantidad(a, n) + esc.cantidad(b, n) == 6


def test_entradas_de_productos_distintos_al_mismo_nivel_no_se_interbloquean(
    esc: Escenario, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Insertar inventario deja un FOR KEY SHARE en el nivel: bloquearlo después no debe chocar.

    La barrera obliga a que las dos transacciones ya hayan insertado antes de bloquear el nivel.
    """
    original = movimiento_service._asegurar_filas
    barrera = threading.Barrier(2)

    def asegurar_y_esperar(*args: Any) -> None:
        original(*args)
        barrera.wait(timeout=10)

    monkeypatch.setattr(movimiento_service, "_asegurar_filas", asegurar_y_esperar)
    n = esc.nivel(1, capacidad_kg=10)
    a, b = esc.producto("A", peso_kg=1), esc.producto("B", peso_kg=1)
    res = esc.en_paralelo([_entrada(a, n, 6), _entrada(b, n, 6)])
    assert sorted(s for s, _ in res) == [201, 400]  # ninguna aborta y RN-03 se respeta
    assert esc.cantidad(a, n) + esc.cantidad(b, n) == 6


def test_eliminar_un_nivel_durante_una_entrada_no_se_interbloquea(
    esc: Escenario, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La entrada inserta inventario y espera a que el DELETE esté bloqueado antes de seguir."""
    n, p = esc.nivel(1), esc.producto("A")
    insertado = threading.Event()
    original = movimiento_service._asegurar_filas

    def asegurar_y_esperar_bloqueo(*args: Any) -> None:
        original(*args)
        insertado.set()
        for _ in range(100):
            with esc.fabrica() as db:
                if db.scalar(text("SELECT count(*) FROM pg_locks WHERE NOT granted")):
                    return
            time.sleep(0.05)

    monkeypatch.setattr(movimiento_service, "_asegurar_filas", asegurar_y_esperar_bloqueo)
    borrado: list[tuple[int, dict]] = []

    def eliminar() -> None:
        assert insertado.wait(timeout=30)
        with TestClient(app, raise_server_exceptions=False) as cliente:
            r = cliente.delete(
                f"/api/v1/ubicaciones/niveles/{n}", headers={"Authorization": f"Bearer {esc.token}"}
            )
            borrado.append((r.status_code, r.json()))

    hilo = threading.Thread(target=eliminar)
    hilo.start()
    ((estado, _),) = esc.en_paralelo([_entrada(p, n, 5)])
    hilo.join(timeout=60)
    assert estado == 201 and esc.cantidad(p, n) == 5
    assert borrado[0][0] == 409 and "tiene movimientos" in borrado[0][1]["detail"]


def test_dos_primeras_entradas_al_mismo_producto_y_nivel_se_suman(esc: Escenario) -> None:
    p, n = esc.producto("P"), esc.nivel(1)
    res = esc.en_paralelo([_entrada(p, n, 4), _entrada(p, n, 5)])
    assert [s for s, _ in res] == [201, 201]
    assert esc.cantidad(p, n) == 9 and esc.movimientos() == 2


def test_traslados_cruzados_simultaneos_no_se_interbloquean(esc: Escenario) -> None:
    p, a, b = esc.producto("P"), esc.nivel(1), esc.nivel(2)
    esc.stock(p, a, 10)
    esc.stock(p, b, 10)
    cruz = [
        (M, {"tipo": "TRASLADO", "producto_id": p, "cantidad": 2, "origen_nivel_id": a, "destino_nivel_id": b}),
        (M, {"tipo": "TRASLADO", "producto_id": p, "cantidad": 3, "origen_nivel_id": b, "destino_nivel_id": a}),
    ]  # fmt: skip
    res = esc.en_paralelo(cruz * 3)
    assert all(s == 201 for s, _ in res)
    assert esc.cantidad(p, a) + esc.cantidad(p, b) == 20


def test_dos_ajustes_simultaneos_del_mismo_original_solo_uno_pasa(esc: Escenario) -> None:
    p, n = esc.producto("P"), esc.nivel(1)
    ((_, creado),) = esc.en_paralelo([_entrada(p, n, 10)])
    ajuste = (f"{M}/{creado['id']}/corregir", {"motivo": "Error"})
    res = esc.en_paralelo([ajuste, ajuste])
    assert sorted(s for s, _ in res) == [201, 409]
    assert "ya fue corregido" in next(c["detail"] for s, c in res if s == 409)
    assert esc.cantidad(p, n) == 0 and esc.movimientos() == 2


def test_una_salida_y_un_ajuste_simultaneos_respetan_rn_01(esc: Escenario) -> None:
    p, n = esc.producto("P"), esc.nivel(1)
    ((_, e),) = esc.en_paralelo([_entrada(p, n, 10)])
    ajuste = (f"{M}/{e['id']}/corregir", {"motivo": "Error"})
    res = esc.en_paralelo([ajuste, _salida(p, n, 4)])
    assert esc.cantidad(p, n) >= 0
    assert sorted(s for s, _ in res) == [201, 400]  # cualquier orden deja un solo éxito


@pytest.mark.parametrize(
    "sentencia", ["UPDATE movimientos SET cantidad = 99", "DELETE FROM movimientos"]
)
def test_el_trigger_impide_update_y_delete_directos_sobre_movimientos(
    esc: Escenario, sentencia: str
) -> None:
    p, n = esc.producto("P"), esc.nivel(1)
    esc.en_paralelo([_entrada(p, n, 10)])
    with esc.fabrica() as db:
        with pytest.raises(DBAPIError, match="no se pueden modificar ni eliminar"):
            db.execute(text(sentencia))
        db.rollback()
    with esc.fabrica() as db:
        assert db.scalar(select(Movimiento.cantidad)) == 10


def test_dos_salidas_simultaneas_que_cruzan_el_minimo_publican_un_solo_evento(
    esc: Escenario,
) -> None:
    """RN-06: mínimo 10, stock 6 + 6; dos salidas de 2 desde niveles distintos (12 -> 10 -> 8)."""
    from app.core import eventos

    p, n1, n2 = esc.producto("P"), esc.nivel(1), esc.nivel(2)
    esc.stock(p, n1, 6)
    esc.stock(p, n2, 6)
    with esc.fabrica() as db:
        db.get(Producto, p).stock_minimo = Decimal(10)  # type: ignore[union-attr]
        db.commit()
    avisos: list[dict] = []
    sus = lambda evento, datos: avisos.append(datos) if evento == "alerta_stock" else None
    eventos.suscribir(sus)
    try:
        res = esc.en_paralelo([_salida(p, n1, 2), _salida(p, n2, 2)])
    finally:
        eventos._suscriptores.remove(sus)
    assert [s for s, _ in res] == [201, 201]
    assert avisos == [{"producto_id": p, "bajo_minimo": True}]


# --- Sugerencias de ubicación (RN-07): confirmar / ignorar concurrentes ---


def _confirmar(sid: int, nivel: int) -> tuple[str, dict]:
    return f"/api/v1/ia/sugerencias/{sid}/confirmar", {"nivel_id": nivel}


def _ignorar(sid: int) -> tuple[str, dict]:
    return f"/api/v1/ia/sugerencias/{sid}/ignorar", {}


def test_dos_confirmaciones_simultaneas_de_la_misma_sugerencia_crean_un_movimiento(
    esc: Escenario,
) -> None:
    p, a, b = esc.producto("P"), esc.nivel(1), esc.nivel(2)
    sid = esc.sugerencia(p, [a, b])
    res = esc.en_paralelo([_confirmar(sid, a), _confirmar(sid, b)])
    assert sorted(s for s, _ in res) == [201, 409]
    assert "ya fue confirmada o ignorada" in next(c["detail"] for s, c in res if s == 409)
    assert esc.movimientos() == 1
    assert esc.cantidad(p, a) + esc.cantidad(p, b) == 5
    assert esc.estado_sugerencia(sid) == ("confirmada", "aceptada")


def test_confirmar_e_ignorar_simultaneos_dejan_un_estado_coherente_sin_interbloqueo(
    esc: Escenario,
) -> None:
    p, a = esc.producto("P"), esc.nivel(1)
    for _ in range(4):  # varias rondas para variar el orden de llegada
        sid = esc.sugerencia(p, [a], cantidad=1)
        antes = esc.movimientos()
        res = esc.en_paralelo([_confirmar(sid, a), _ignorar(sid)])
        codigos = {s for s, _ in res}
        assert codigos in ({201, 409}, {200, 409}), res
        estado, resultado = esc.estado_sugerencia(sid)
        if estado == "confirmada":
            assert resultado == "aceptada" and esc.movimientos() == antes + 1
        else:
            assert (estado, resultado) == ("ignorada", "ignorada")
            assert esc.movimientos() == antes


# --- Layout 3D (RN-09): un borrador y un publicado como máximo ---

L3D = "/api/v1/almacen/layout"


def test_dos_propuestas_simultaneas_dejan_un_borrador_y_un_409(esc: Escenario) -> None:
    esc.nivel(1)
    resultados = esc.en_paralelo([(f"{L3D}/propuesta", {}), (f"{L3D}/propuesta", {})])
    assert sorted(r[0] for r in resultados) == [201, 409]
    with esc.fabrica() as db:
        from app.models.modelo3d import Modelo3D

        assert db.scalar(select(func.count()).select_from(Modelo3D)) == 1


def test_dos_publicaciones_simultaneas_una_publica_y_la_otra_da_404(esc: Escenario) -> None:
    esc.nivel(1)
    assert esc.en_paralelo([(f"{L3D}/propuesta", {})])[0][0] == 201
    resultados = esc.en_paralelo(
        [(f"{L3D}/borrador/publicar", {}), (f"{L3D}/borrador/publicar", {})]
    )
    assert sorted(r[0] for r in resultados) == [200, 404]
    with esc.fabrica() as db:
        from app.models.modelo3d import Modelo3D

        estados = list(db.scalars(select(Modelo3D.estado)))
        assert estados == ["publicado"]
