"""Ruta más corta (P-14, AC-44, AC-67, AC-74): A* en grilla de 0,5 m sobre los pasillos."""

import math
import sys
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import seed
from app.schemas.layout import EntradaLayout
from app.services import ruta_service as rs
from tests.layout_helpers import layout_demo
from tests.ruta_helpers import (
    SIN_CAMINO,
    SIN_LAYOUT,
    crear_niveles_en_bd,
    estante_manual,
    largo_de,
    layout_manual,
    pasillo_central,
    pasillo_manual,
    publicar_layout,
    segmentos_cruzan_estantes,
)

URL = "/api/v1/almacen/ruta"
ROLES = ("admin", "supervisor", "operario", "consulta")


# --- Funciones puras: grilla conocida ---


def test_grilla_conocida_largo_esperado_y_extremos() -> None:
    layout = pasillo_central()
    g = rs.construir_grilla(layout)
    r = rs.ruta(g, 1)
    assert r.encontrada and r.motivo == "ok" and r.mensaje is None
    # Entrada (0, 3) -> celda (0, 6), centro (0.25, 3.25); meta: frente de E1 (4.75, 2.25):
    # 9 celdas en x y 2 en z = 7 pasos rectos + 2 diagonales, más el tramo entrada -> centro.
    esperado = math.hypot(0.25, 0.25) + (7 + 2 * math.sqrt(2)) * 0.5
    assert r.longitud_m == pytest.approx(esperado, abs=0.01)
    assert r.puntos[0] == (0, 3)
    assert r.puntos[-1] == (4.75, 2.25)
    assert r.longitud_m == pytest.approx(largo_de(r.puntos), abs=0.01)
    assert not segmentos_cruzan_estantes(r.puntos, layout)


def test_los_puntos_son_solo_vertices() -> None:
    r = rs.ruta(rs.construir_grilla(pasillo_central()), 2)
    for a, b, c in zip(r.puntos, r.puntos[1:], r.puntos[2:], strict=False):
        cruz = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        assert abs(cruz) > 1e-6, f"{b} es un punto intermedio de un tramo recto"


def test_simplificar_quita_intermedios_y_repetidos() -> None:
    pts = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (2.0, 0.0), (2.0, 1.0), (2.0, 2.0), (3.0, 3.0)]
    assert rs.simplificar(pts) == [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (3.0, 3.0)]


def test_no_corta_esquinas_en_diagonal() -> None:
    # 3x3 libre salvo (1, 0): de (0, 0) a (1, 1) la diagonal rozaría la celda bloqueada.
    libre = bytearray([1, 0, 1, 1, 1, 1, 1, 1, 1])
    g = rs.Grilla(3, 3, libre, (0.0, 0.0))
    assert rs.a_estrella(g, (0, 0), [(1, 1)])[0] == [(0, 0), (0, 1), (1, 1)]


def test_el_estante_manda_sobre_el_pasillo() -> None:
    # Pasillo ancho que cubre al estante: aun así sus celdas están bloqueadas.
    layout = layout_manual([pasillo_manual(1, 1, 3, 9, 3, ancho=6)], [estante_manual(1, 5, 3, [1])])
    g = rs.construir_grilla(layout)
    assert not g.transitable(10, 6) and not g.transitable(9, 5)
    assert g.transitable(10, 4)


@pytest.mark.parametrize(
    ("rotacion", "fin"),
    [(0, (5.75, 6.75)), (90, (6.75, 5.75)), (180, (5.75, 5.25)), (270, (5.25, 5.75))],
)
def test_rotaciones_el_destino_esta_frente_al_estante(rotacion: int, fin: tuple) -> None:
    # Estante de 2 x 1 m en el centro de un salón libre de 12 x 12 m.
    layout = layout_manual(
        [pasillo_manual(1, 1, 6, 11, 6, ancho=10)],
        [estante_manual(1, 6, 6, [1], rotacion=rotacion)],
        largo=12,
        ancho=12,
        entrada=(0, 6),
    )
    r = rs.ruta(rs.construir_grilla(layout), 1)
    assert r.encontrada
    assert r.puntos[-1] == fin
    assert not segmentos_cruzan_estantes(r.puntos, layout)


def test_destino_encerrado_es_sin_camino() -> None:
    # B pegado al frente de A: la fila frontal de A queda bajo B.
    layout = layout_manual(
        [pasillo_manual(1, 1, 3, 9, 3, ancho=4)],
        [estante_manual(1, 5, 3, [1]), estante_manual(2, 5, 4, [2])],
    )
    r = rs.ruta(rs.construir_grilla(layout), 1)
    assert (r.encontrada, r.motivo, r.puntos, r.longitud_m) == (False, "sin_camino", [], None)
    assert r.mensaje == SIN_CAMINO


def test_pasillo_aislado_es_sin_camino() -> None:
    # Un muro de estantes (x 5,5-6,5) separa la franja de la entrada del pasillo de la derecha.
    layout = layout_manual(
        [pasillo_manual(1, 7, 3, 9, 3)],
        [
            estante_manual(1, 6, 3, [1], rotacion=90, largo=6),  # muro
            estante_manual(2, 8, 1.5, [2]),  # en el pasillo aislado
            estante_manual(3, 3, 1.5, [3], rotacion=270),  # su frente (x = 2,5) cae en la franja
        ],
    )
    g = rs.construir_grilla(layout)
    assert rs.ruta(g, 3).encontrada
    assert rs.ruta(g, 2).motivo == "sin_camino"
    assert rs.ruta(g, 1).motivo == "sin_camino"  # el frente del muro no es transitable
    assert rs.ruta(g, 3, desde_nivel_id=2).motivo == "sin_camino"


def test_desde_otro_nivel_parte_del_frente_de_ese_nivel() -> None:
    layout = pasillo_central()
    g = rs.construir_grilla(layout)
    r = rs.ruta(g, 2, desde_nivel_id=1)
    assert r.encontrada
    assert r.puntos[0] == (4.75, 2.25)  # frente de E1
    assert r.puntos[-1] == (4.75, 3.75)  # frente de E2 (cara -z en z = 4, celda 3,5-4)
    assert r.longitud_m == pytest.approx(1.5, abs=0.01)
    assert not segmentos_cruzan_estantes(r.puntos, layout)


def test_desde_el_mismo_estante_da_ruta_de_longitud_cero() -> None:
    r = rs.ruta(rs.construir_grilla(pasillo_central()), 1, desde_nivel_id=1)
    assert r.encontrada and r.longitud_m == 0
    assert r.puntos == [(4.75, 2.25), (4.75, 2.25)]


def test_si_el_centro_del_frente_no_es_alcanzable_usa_otra_celda_de_la_fila() -> None:
    # La celda frente al centro de E1 es un pilar (estante 3): se llega por otra celda de la fila.
    layout = layout_manual(
        [pasillo_manual(1, 1, 3, 9, 3)],
        [
            estante_manual(1, 5, 1.5, [1]),
            estante_manual(3, 4.75, 2.25, [3], largo=0.5, fondo=0.5),
        ],
    )
    r = rs.ruta(rs.construir_grilla(layout), 1)
    assert r.encontrada
    assert r.puntos[-1] != (4.75, 2.25)
    assert not segmentos_cruzan_estantes(r.puntos, layout)


def test_entrada_en_otra_pared_sin_conexion_es_sin_camino() -> None:
    # Con la entrada en la pared norte (z = 0) la franja no toca el pasillo (z 2-4).
    layout = layout_manual(
        [pasillo_manual(1, 1, 3, 9, 3)], [estante_manual(1, 5, 1.5, [1])], entrada=(2, 0)
    )
    assert rs.ruta(rs.construir_grilla(layout), 1).motivo == "sin_camino"


# --- Layout determinista del seed ---


def test_los_54_niveles_del_seed_son_alcanzables_sin_cruzar_estantes() -> None:
    layout = layout_demo()
    g = rs.construir_grilla(layout)
    niveles = [n.nivel_id for e in layout.estantes for n in e.niveles]
    assert len(niveles) == 54
    for nivel_id in niveles:
        r = rs.ruta(g, nivel_id)
        assert r.encontrada, nivel_id
        assert r.puntos[0] == (0, 12)
        assert r.longitud_m == pytest.approx(largo_de(r.puntos), abs=0.01)
        assert not segmentos_cruzan_estantes(r.puntos, layout), nivel_id
    # Todos los niveles de un estante comparten destino.
    assert rs.ruta(g, 1).puntos == rs.ruta(g, 3).puntos


def test_el_destino_del_seed_queda_frente_a_la_cara_del_estante() -> None:
    layout = layout_demo()
    g = rs.construir_grilla(layout)
    for e in layout.estantes:  # rotacion 0: frente +z
        x, z = rs.ruta(g, e.niveles[0].nivel_id).puntos[-1]
        c = rs.huella(e)
        assert c.x0 <= x <= c.x1
        assert 0 < z - c.z1 <= 0.5


def test_distancias_con_un_recorrido_coinciden_con_la_longitud_de_cada_ruta() -> None:
    layout = layout_demo()
    g = rs.construir_grilla(layout)
    niveles = [n.nivel_id for e in layout.estantes for n in e.niveles] + [999]
    d = rs.distancias_a_niveles(g, niveles)
    assert d[999] is None
    for nivel_id in niveles[:-1]:
        assert d[nivel_id] == pytest.approx(rs.ruta(g, nivel_id).longitud_m, abs=0.01)


def test_la_franja_del_seed_llega_hasta_el_primer_estante() -> None:
    layout = layout_demo()
    franja = rs.caja_franja(layout, [rs.huella(e) for e in layout.estantes])
    assert (franja.x0, franja.x1, franja.z0, franja.z1) == (0, 2.5, 0, 25)


# --- Endpoint ---


@pytest.fixture
def con_layout(db: Session, usuarios, crear_nivel):
    """Niveles 1 y 2 en la BD y el layout pasillo_central publicado."""
    crear_nivel(estante="E1")
    crear_nivel(estante="E2")
    publicar_layout(db, pasillo_central(), usuarios["admin"].id)


@pytest.mark.parametrize("rol", ROLES)
def test_los_cuatro_roles_piden_la_ruta(client: TestClient, headers, con_layout, rol: str) -> None:
    r = client.get(URL, params={"nivel_id": 1}, headers=headers(rol))
    assert r.status_code == 200
    cuerpo = r.json()
    assert set(cuerpo) == {"encontrada", "motivo", "puntos", "longitud_m", "mensaje"}
    assert (cuerpo["encontrada"], cuerpo["motivo"], cuerpo["mensaje"]) == (True, "ok", None)
    assert cuerpo["puntos"][0] == [0, 3] and cuerpo["puntos"][-1] == [4.75, 2.25]
    assert cuerpo["longitud_m"] == pytest.approx(5.27, abs=0.01)


def test_ruta_desde_otro_nivel(client: TestClient, headers, con_layout) -> None:
    r = client.get(URL, params={"nivel_id": 2, "desde_nivel_id": 1}, headers=headers("consulta"))
    assert r.status_code == 200
    assert r.json()["puntos"][0] == [4.75, 2.25] and r.json()["longitud_m"] == 1.5


def test_ruta_sin_token_es_401(client: TestClient) -> None:
    assert client.get(URL, params={"nivel_id": 1}).status_code == 401


@pytest.mark.parametrize(
    "params", [{}, {"nivel_id": "x"}, {"nivel_id": 0}, {"nivel_id": 1, "desde_nivel_id": "y"}]
)
def test_ruta_con_parametros_invalidos_es_422(client: TestClient, headers, params) -> None:
    assert client.get(URL, params=params, headers=headers("admin")).status_code == 422


def test_ruta_de_nivel_inexistente_es_404(client: TestClient, headers, con_layout) -> None:
    r = client.get(URL, params={"nivel_id": 999}, headers=headers("operario"))
    assert (r.status_code, r.json()["detail"]) == (404, "Nivel 999 no encontrado")
    r = client.get(URL, params={"nivel_id": 1, "desde_nivel_id": 998}, headers=headers("operario"))
    assert (r.status_code, r.json()["detail"]) == (404, "Nivel 998 no encontrado")


def test_ruta_de_nivel_que_no_esta_en_el_layout_publicado_es_404(
    client: TestClient, headers, con_layout, crear_nivel
) -> None:
    nuevo = crear_nivel(estante="E3")  # creado después de publicar: el layout no lo dibuja
    r = client.get(URL, params={"nivel_id": nuevo.id}, headers=headers("admin"))
    assert (r.status_code, r.json()["detail"]) == (404, f"Nivel {nuevo.id} no encontrado")
    r = client.get(
        URL, params={"nivel_id": 1, "desde_nivel_id": nuevo.id}, headers=headers("admin")
    )
    assert r.status_code == 404


def test_ac_74_sin_layout_publicado_es_200_con_bandera(
    client: TestClient, headers, crear_nivel
) -> None:
    nivel = crear_nivel()
    r = client.get(URL, params={"nivel_id": nivel.id}, headers=headers("consulta"))
    assert r.status_code == 200
    assert r.json() == {
        "encontrada": False,
        "motivo": "sin_layout",
        "puntos": [],
        "longitud_m": None,
        "mensaje": SIN_LAYOUT,
    }


def test_ac_67_sin_camino_es_200_con_bandera(
    client: TestClient, headers, db: Session, usuarios, crear_nivel
) -> None:
    crear_nivel(estante="E1")
    crear_nivel(estante="E2")
    cerrado = layout_manual(
        [pasillo_manual(1, 1, 3, 9, 3, ancho=4)],
        [estante_manual(1, 5, 3, [1]), estante_manual(2, 5, 4, [2])],
    )
    publicar_layout(db, cerrado, usuarios["admin"].id)
    r = client.get(URL, params={"nivel_id": 1}, headers=headers("operario"))
    assert r.status_code == 200
    assert r.json() == {
        "encontrada": False,
        "motivo": "sin_camino",
        "puntos": [],
        "longitud_m": None,
        "mensaje": SIN_CAMINO,
    }


def test_la_ruta_usa_el_layout_publicado_del_seed(
    client: TestClient, headers, estructura_bd: Session, usuarios
) -> None:
    seed.asegurar_layout(estructura_bd, seed.Resumen())
    r = client.get(URL, params={"nivel_id": 54}, headers=headers("operario")).json()
    assert r["encontrada"] and r["puntos"][0] == [0, 12]
    assert r["longitud_m"] == pytest.approx(37.97, abs=0.01)


# --- Rendimiento ---


def _layout_grande(niveles_por_estante: int = 5):
    """~2000 niveles: 10 zonas x 4 pasillos x 10 estantes x 5 niveles, en 420 x 100 m."""
    from app.services.layout_generador import generar_determinista

    ids = iter(range(1, 100_000))
    estante_id = pasillo_id = 0
    zonas = []
    for zi in range(1, 11):
        pasillos = []
        for _ in range(4):
            pasillo_id += 1
            estantes = []
            for _ in range(10):
                estante_id += 1
                niveles = [
                    {"nivel_id": next(ids), "numero": k, "alto_m": 1, "capacidad_kg": 1,
                     "capacidad_m3": 1}
                    for k in range(1, niveles_por_estante + 1)
                ]  # fmt: skip
                estantes.append(
                    {"id": estante_id, "codigo": "E", "largo_m": 3.5, "fondo_m": 1,
                     "alto_m": 5, "niveles": niveles}
                )  # fmt: skip
            pasillos.append({"id": pasillo_id, "codigo": "P", "ancho_m": 3, "estantes": estantes})
        zonas.append({"id": zi, "codigo": f"Z{zi}", "nombre": "z", "pasillos": pasillos})
    estructura = {
        "almacen": {"largo": 420, "ancho": 100, "alto": 10, "entrada": {"x": 0, "z": 50}},
        "zonas": zonas,
    }
    return generar_determinista(estructura)


def test_rendimiento_con_2000_niveles_la_ruta_tarda_menos_de_1_s(
    client: TestClient, headers, db: Session, usuarios
) -> None:
    layout = _layout_grande()
    assert sum(len(e.niveles) for e in layout.estantes) == 2000
    crear_niveles_en_bd(db, 2000)
    publicar_layout(db, layout, usuarios["admin"].id)
    for nivel_id in (1, 1000, 2000):
        inicio = time.perf_counter()
        r = client.get(URL, params={"nivel_id": nivel_id}, headers=headers("operario"))
        segundos = time.perf_counter() - inicio
        assert r.status_code == 200 and r.json()["encontrada"] is True
        assert segundos < 1, f"nivel {nivel_id}: {segundos:.2f} s"


def test_rendimiento_peor_caso_sin_camino_recorre_todo_lo_alcanzable_en_menos_de_1_s() -> None:
    # Entrada en la pared z = 0: la franja (84 x 840 celdas) no toca ningún pasillo, así que el
    # A* agota toda la franja antes de rendirse.
    layout = _layout_grande()
    aislada = layout.model_copy(
        update={"almacen": layout.almacen.model_copy(update={"entrada": EntradaLayout(x=210, z=0)})}
    )
    g = rs.construir_grilla(aislada)
    assert sum(g.libre) > 50_000
    # Se mide el cálculo, no el instrumento: el trazador de cobertura multiplica el tiempo de un bucle
    # de Python puro y los demás workers de pytest compiten por la CPU (por eso process_time).
    trazador = sys.gettrace()
    sys.settrace(None)
    try:
        inicio = time.process_time()
        r = rs.ruta(g, 2000)
        segundos = time.process_time() - inicio
    finally:
        sys.settrace(trazador)
    assert r.motivo == "sin_camino"
    assert segundos < 1, f"{segundos:.2f} s"
