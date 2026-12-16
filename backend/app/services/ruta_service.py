"""Ruta más corta por los pasillos del layout publicado (P-14, ADR-08, AC-44, AC-67, AC-74).

Dos capas: la grilla y el A* son funciones puras (sin BD, probadas con layouts armados a mano) y
`calcular_ruta` / `distancias_a_niveles` leen el layout publicado y las usan.

Modelo (specs/almacen-3d.md, sección 11): grilla de 0,5 m sobre `x ∈ [0, largo]`, `z ∈ [0, ancho]`.
Una celda es transitable si su centro cae en un rectángulo de pasillo o en la franja libre pegada a
la pared de la entrada (hasta el primer estante) y NO se superpone con la huella de ningún estante
(los estantes mandan). Se mueve en 8 direcciones (costo 1 o raíz de 2 celdas) sin cortar esquinas:
una diagonal exige que sus dos celdas ortogonales sean transitables, así el trazo nunca roza un
estante. El destino es una celda de pasillo frente al estante (frente según `rotacion`).
"""

import heapq
import itertools
import math
from dataclasses import dataclass, field
from typing import NamedTuple

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.modelo3d import Modelo3D
from app.models.nivel import Nivel
from app.schemas.layout import EstanteLayout, Layout, PasilloLayout
from app.schemas.ruta import RutaOut

CELDA = 0.5  # metros por lado (P-14)
EPS = 1e-6
RAIZ2 = math.sqrt(2.0)
MSG_SIN_CAMINO = "No se encontró una ruta por los pasillos"
MSG_SIN_LAYOUT = (
    "Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta."
)
Punto = tuple[float, float]
Celda = tuple[int, int]  # (i sobre x, j sobre z)


class Caja(NamedTuple):
    x0: float
    x1: float
    z0: float
    z1: float


@dataclass
class Grilla:
    nx: int
    nz: int
    libre: bytearray  # nx * nz; 1 = transitable
    entrada: Punto
    estantes: dict[int, EstanteLayout] = field(default_factory=dict)  # nivel_id -> estante
    _frentes: dict[int, list[Celda]] = field(default_factory=dict)

    def transitable(self, i: int, j: int) -> bool:
        return 0 <= i < self.nx and 0 <= j < self.nz and bool(self.libre[j * self.nx + i])


# --- Construcción de la grilla ---


def huella(e: EstanteLayout) -> Caja:
    """Caja del estante en planta (sección 3.1): con 90/270 se intercambian largo y fondo."""
    dx, dz = (e.largo, e.fondo) if e.rotacion in (0, 180) else (e.fondo, e.largo)
    return Caja(e.x - dx / 2, e.x + dx / 2, e.z - dz / 2, e.z + dz / 2)


def _solapadas(a: float, b: float, n: int) -> range:
    """Celdas con área en común con (a, b)."""
    return range(max(0, math.floor((a + EPS) / CELDA)), min(n, math.ceil((b - EPS) / CELDA)))


def _por_centro(a: float, b: float, n: int) -> range:
    """Celdas cuyo centro está en [a, b]."""
    return range(
        max(0, math.ceil(a / CELDA - 0.5 - EPS)), min(n, math.floor(b / CELDA - 0.5 + EPS) + 1)
    )


def _caja_pasillo(p: PasilloLayout) -> Caja:
    """Rectángulo del pasillo: su segmento ensanchado `ancho / 2` a cada lado (sección 3.1)."""
    m = p.ancho / 2
    if p.z1 == p.z2:
        return Caja(min(p.x1, p.x2), max(p.x1, p.x2), p.z1 - m, p.z1 + m)
    return Caja(p.x1 - m, p.x1 + m, min(p.z1, p.z2), max(p.z1, p.z2))


def caja_franja(layout: Layout, cajas: list[Caja]) -> Caja:
    """Franja libre: pegada a la pared de la entrada, a todo su largo, hasta el primer estante."""
    a, (ex, ez) = layout.almacen, (layout.almacen.entrada.x, layout.almacen.entrada.z)
    paredes = [(ex, "x0"), (a.largo - ex, "x1"), (ez, "z0"), (a.ancho - ez, "z1")]
    pared = min(paredes, key=lambda t: t[0])[1]  # la más cercana; empate: x0, x1, z0, z1
    if pared == "x0":
        return Caja(0, min((c.x0 for c in cajas), default=a.largo), 0, a.ancho)
    if pared == "x1":
        return Caja(max((c.x1 for c in cajas), default=0), a.largo, 0, a.ancho)
    if pared == "z0":
        return Caja(0, a.largo, 0, min((c.z0 for c in cajas), default=a.ancho))
    return Caja(0, a.largo, max((c.z1 for c in cajas), default=0), a.ancho)


def construir_grilla(layout: Layout) -> Grilla:
    nx, nz = (
        math.ceil(layout.almacen.largo / CELDA - EPS),
        math.ceil(layout.almacen.ancho / CELDA - EPS),
    )
    libre = bytearray(nx * nz)
    cajas = [huella(e) for e in layout.estantes]
    zonas = [_caja_pasillo(p) for p in layout.pasillos] + [caja_franja(layout, cajas)]
    for c in zonas:
        for j in _por_centro(c.z0, c.z1, nz):
            for i in _por_centro(c.x0, c.x1, nx):
                libre[j * nx + i] = 1
    for c in cajas:  # los estantes mandan sobre pasillos y franja
        for j in _solapadas(c.z0, c.z1, nz):
            for i in _solapadas(c.x0, c.x1, nx):
                libre[j * nx + i] = 0
    estantes = {n.nivel_id: e for e in layout.estantes for n in e.niveles}
    entrada = (layout.almacen.entrada.x, layout.almacen.entrada.z)
    return Grilla(nx, nz, libre, entrada, estantes)


def _centro(c: Celda) -> Punto:
    return ((c[0] + 0.5) * CELDA, (c[1] + 0.5) * CELDA)


def frente(g: Grilla, nivel_id: int) -> list[Celda]:
    """Celdas transitables de la fila pegada a la cara frontal del estante, de la más cercana al
    centro de la cara a la más lejana. Vacía si el estante da a un obstáculo o a la pared."""
    if nivel_id not in g._frentes:
        g._frentes[nivel_id] = _calcular_frente(g, g.estantes[nivel_id])
    return g._frentes[nivel_id]


def _calcular_frente(g: Grilla, e: EstanteLayout) -> list[Celda]:
    c = huella(e)
    horizontal = e.rotacion in (0, 180)  # frente sobre z (0 -> +z, 180 -> -z); si no, sobre x
    if e.rotacion == 0:
        fila = math.ceil((c.z1 - EPS) / CELDA)
    elif e.rotacion == 180:
        fila = math.floor((c.z0 + EPS) / CELDA) - 1
    elif e.rotacion == 90:
        fila = math.ceil((c.x1 - EPS) / CELDA)
    else:
        fila = math.floor((c.x0 + EPS) / CELDA) - 1
    celdas = (
        [(i, fila) for i in _solapadas(c.x0, c.x1, g.nx)]
        if horizontal
        else [(fila, j) for j in _solapadas(c.z0, c.z1, g.nz)]
    )
    eje = 0 if horizontal else 1
    medio = e.x if horizontal else e.z
    validas = [t for t in celdas if g.transitable(*t)]
    return sorted(validas, key=lambda t: (abs(_centro(t)[eje] - medio), t))


def celda_entrada(g: Grilla) -> Celda | None:
    """Celda transitable que contiene el punto de entrada (si está en una arista, prueba ambas)."""
    ex, ez = g.entrada
    bases = (math.floor(ex / CELDA + EPS), math.floor(ez / CELDA + EPS))
    for di in (0, -1):
        for dj in (0, -1):
            i, j = min(bases[0] + di, g.nx - 1), min(bases[1] + dj, g.nz - 1)
            if g.transitable(i, j):
                return (i, j)
    return None


# --- A* y recorrido completo ---
#
# Los bucles trabajan sobre la grilla con un borde de una celda bloqueada y con índices planos
# (`idx = (j + 1) * ancho + (i + 1)`): sin comprobar límites ni crear tuplas por vecino. Es la
# parte caliente (con ~2000 niveles la grilla pasa de 100 000 celdas).


def _con_borde(g: Grilla) -> tuple[bytearray, int]:
    ancho = g.nx + 2
    relleno = bytearray(ancho * (g.nz + 2))
    for j in range(g.nz):
        desde = (j + 1) * ancho + 1
        relleno[desde : desde + g.nx] = g.libre[j * g.nx : (j + 1) * g.nx]
    return relleno, ancho


def _pasos(ancho: int) -> list[tuple[int, int, int, float, bool]]:
    """(desplazamiento, di, dj, costo, es_diagonal)."""
    rectos = [(-1, -1, 0), (1, 1, 0), (-ancho, 0, -1), (ancho, 0, 1)]
    diagonales = [(-ancho - 1, -1, -1), (-ancho + 1, 1, -1), (ancho - 1, -1, 1), (ancho + 1, 1, 1)]
    return [(o, di, dj, 1.0, False) for o, di, dj in rectos] + [
        (o, di, dj, RAIZ2, True) for o, di, dj in diagonales
    ]


def _heuristica(i: int, j: int, caja: tuple[int, int, int, int]) -> float:
    """Distancia octil a la caja (en celdas) de las metas: admisible y consistente."""
    dx = max(caja[0] - i, 0, i - caja[1])
    dz = max(caja[2] - j, 0, j - caja[3])
    return dx + dz + (RAIZ2 - 2.0) * min(dx, dz)


def _idx(c: Celda, ancho: int) -> int:
    return (c[1] + 1) * ancho + c[0] + 1


def _celda(idx: int, ancho: int) -> Celda:
    j, i = divmod(idx, ancho)
    return (i - 1, j - 1)


def a_estrella(
    g: Grilla, inicio: Celda, metas: list[Celda]
) -> tuple[list[Celda] | None, set[Celda]]:
    """(camino de menor costo hasta la meta más barata, celdas alcanzadas).

    Sin camino devuelve `(None, alcanzables)`: el A* agotó TODO lo alcanzable desde `inicio`, así
    que el llamador sabe sin otra búsqueda cuáles de otras metas se podrían alcanzar.
    """
    libre, ancho = _con_borde(g)
    pasos = _pasos(ancho)
    destinos = {_idx(m, ancho) for m in metas}
    caja = (
        min(m[0] for m in metas),
        max(m[0] for m in metas),
        min(m[1] for m in metas),
        max(m[1] for m in metas),
    )
    ini = _idx(inicio, ancho)
    costo = {ini: 0.0}
    padre: dict[int, int] = {}
    cola = [(_heuristica(*inicio, caja), 0.0, ini)]  # (f, -g, idx): a igual f, el más avanzado
    while cola:
        _, menos_g, actual = heapq.heappop(cola)
        if actual in destinos:
            return [_celda(i, ancho) for i in _reconstruir(padre, actual)], set()
        g_actual = costo[actual]
        if -menos_g > g_actual + EPS:
            continue  # entrada vieja de la cola
        j, i = divmod(actual, ancho)
        for desp, di, dj, paso, diagonal in pasos:
            vecino = actual + desp
            if not libre[vecino] or (
                diagonal and not (libre[actual + di] and libre[actual + dj * ancho])
            ):
                continue  # bloqueada, o diagonal que cortaría la esquina de un estante
            nuevo = g_actual + paso
            if nuevo < costo.get(vecino, math.inf) - EPS:
                costo[vecino] = nuevo
                padre[vecino] = actual
                h = _heuristica(i + di - 1, j + dj - 1, caja)
                heapq.heappush(cola, (nuevo + h, -nuevo, vecino))
    return None, {_celda(i, ancho) for i in costo}


def _reconstruir(padre: dict[int, int], fin: int) -> list[int]:
    camino = [fin]
    while camino[-1] in padre:
        camino.append(padre[camino[-1]])
    return camino[::-1]


def distancias(g: Grilla, inicio: Celda) -> dict[Celda, float]:
    """Costo (en celdas) mínimo desde `inicio` a cada celda alcanzable: UN recorrido para todos."""
    libre, ancho = _con_borde(g)
    pasos = _pasos(ancho)
    ini = _idx(inicio, ancho)
    costo = {ini: 0.0}
    cola = [(0.0, ini)]
    while cola:
        d, actual = heapq.heappop(cola)
        if d > costo[actual] + EPS:
            continue
        for desp, di, dj, paso, diagonal in pasos:
            vecino = actual + desp
            if not libre[vecino] or (
                diagonal and not (libre[actual + di] and libre[actual + dj * ancho])
            ):
                continue
            if d + paso < costo.get(vecino, math.inf) - EPS:
                costo[vecino] = d + paso
                heapq.heappush(cola, (d + paso, vecino))
    return {_celda(i, ancho): c for i, c in costo.items()}


# --- Resultado: puntos simplificados y longitud ---


def simplificar(puntos: list[Punto]) -> list[Punto]:
    """Deja solo los vértices (quita puntos intermedios alineados y repetidos)."""
    limpios: list[Punto] = []
    for p in puntos:
        if limpios and math.dist(limpios[-1], p) < EPS:
            continue
        while len(limpios) >= 2 and _alineados(limpios[-2], limpios[-1], p):
            limpios.pop()
        limpios.append(p)
    return limpios


def _alineados(a: Punto, b: Punto, c: Punto) -> bool:
    """b está en el segmento a-c (colineal y sin retroceso)."""
    ux, uz, vx, vz = b[0] - a[0], b[1] - a[1], c[0] - b[0], c[1] - b[1]
    return abs(ux * vz - uz * vx) < EPS and ux * vx + uz * vz > 0


def longitud(puntos: list[Punto]) -> float:
    return sum(math.dist(a, b) for a, b in itertools.pairwise(puntos))


def _redondear(p: Punto) -> Punto:
    return (round(p[0], 3), round(p[1], 3))


def camino_a_puntos(g: Grilla, camino: list[Celda], desde_entrada: bool) -> list[Punto]:
    """Vértices en metros. Con `desde_entrada` el primer punto es la entrada exacta."""
    puntos = ([g.entrada] if desde_entrada else []) + [_centro(c) for c in camino]
    puntos = [_redondear(p) for p in simplificar(puntos)]
    return puntos if len(puntos) > 1 else puntos * 2  # origen = destino: [p, p], longitud 0


def _ruta_ok(puntos: list[Punto]) -> RutaOut:
    return RutaOut(
        encontrada=True,
        motivo="ok",
        puntos=puntos,
        longitud_m=round(longitud(puntos), 2),
        mensaje=None,
    )


def sin_camino() -> RutaOut:
    return RutaOut(
        encontrada=False, motivo="sin_camino", puntos=[], longitud_m=None, mensaje=MSG_SIN_CAMINO
    )


def sin_layout() -> RutaOut:
    return RutaOut(
        encontrada=False, motivo="sin_layout", puntos=[], longitud_m=None, mensaje=MSG_SIN_LAYOUT
    )


def _mejor_camino(g: Grilla, inicio: Celda, metas: list[Celda]) -> list[Celda] | None:
    """Prefiere la celda frente al centro del estante; si no se llega, cualquiera de la fila."""
    camino, alcanzables = a_estrella(g, inicio, metas[:1])
    if camino is not None:
        return camino
    otras = [m for m in metas[1:] if m in alcanzables]  # sin una segunda búsqueda a ciegas
    return a_estrella(g, inicio, otras)[0] if otras else None


def ruta(g: Grilla, nivel_id: int, desde_nivel_id: int | None = None) -> RutaOut:
    """Ruta desde la entrada (o desde el frente de `desde_nivel_id`) hasta el frente del nivel."""
    metas = frente(g, nivel_id)
    if desde_nivel_id is None:
        inicio = celda_entrada(g)
        origenes = [inicio] if inicio else []
    else:
        origenes = frente(g, desde_nivel_id)[:1]
    if not metas or not origenes:
        return sin_camino()
    camino = _mejor_camino(g, origenes[0], metas)
    if camino is None:
        return sin_camino()
    return _ruta_ok(camino_a_puntos(g, camino, desde_entrada=desde_nivel_id is None))


def distancias_a_niveles(g: Grilla, nivel_ids: list[int]) -> dict[int, float | None]:
    """Metros desde la entrada hasta el frente de cada nivel, con UN solo recorrido.

    Mismo criterio que la ruta (incluye el tramo de la entrada exacta a su celda): si el nivel no
    está en el layout o no se llega, `None`. Con varias celdas de frente, la más cercana al centro
    que se alcance por el camino más corto.
    """
    inicio = celda_entrada(g)
    if inicio is None:
        return dict.fromkeys(nivel_ids)
    costo = distancias(g, inicio)
    tramo = math.dist(g.entrada, _centro(inicio))
    resultado: dict[int, float | None] = {}
    for nivel_id in nivel_ids:
        metas = frente(g, nivel_id) if nivel_id in g.estantes else []
        preferida = metas[0] if metas and metas[0] in costo else None
        alcanzables = [costo[m] for m in metas if m in costo]
        mejor = costo[preferida] if preferida else (min(alcanzables) if alcanzables else None)
        resultado[nivel_id] = None if mejor is None else round(tramo + mejor * CELDA, 2)
    return resultado


# --- Acceso a BD ---


def layout_publicado(db: Session) -> Layout | None:
    datos = db.scalar(select(Modelo3D.layout).where(Modelo3D.estado == "publicado"))
    return None if datos is None else Layout.model_validate(datos)


def calcular_ruta(db: Session, nivel_id: int, desde_nivel_id: int | None) -> RutaOut:
    """`GET /almacen/ruta`: 200 con bandera para sin layout y sin camino; 404 si el nivel no existe
    o no está en el layout publicado (P-03, P-14, AC-67, AC-74)."""
    for pedido in (nivel_id, desde_nivel_id):
        if pedido is not None and db.get(Nivel, pedido) is None:
            raise HTTPException(status_code=404, detail=f"Nivel {pedido} no encontrado")
    layout = layout_publicado(db)
    if layout is None:
        return sin_layout()
    g = construir_grilla(layout)
    for pedido in (nivel_id, desde_nivel_id):
        if pedido is not None and pedido not in g.estantes:
            raise HTTPException(status_code=404, detail=f"Nivel {pedido} no encontrado")
    return ruta(g, nivel_id, desde_nivel_id)


def distancias_entrada(db: Session, nivel_ids: list[int]) -> dict[int, float | None] | None:
    """Metros a la entrada por nivel, o `None` si no hay layout publicado (se usa el sustituto)."""
    layout = layout_publicado(db)
    if layout is None:
        return None
    return distancias_a_niveles(construir_grilla(layout), nivel_ids)
