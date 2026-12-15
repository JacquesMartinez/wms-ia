"""Planificador de movimientos demo: simula el inventario en memoria y emite eventos válidos.

No toca la BD. Garantiza por construcción RN-01 (nunca se saca más de lo que hay) y RN-03
(cada nivel queda dentro de su banda de ocupación, siempre < 98 %), y deja los niveles en los
tres colores de RN-11: verde (< 70 %), amarillo (70-90 %) y rojo (> 90 %). Los niveles rojos
solo reciben la carga inicial; los demás se mueven dentro de su banda. Las cantidades son
múltiplos de 1 (o de 0,5 en productos con decimales), exactas en coma flotante.
"""

import math
import random
from dataclasses import dataclass, field
from itertools import accumulate

# perfil -> (ocupación mínima, máxima) permitida al operar; rojo no opera tras la carga.
BANDAS = {"verde": (0.0, 0.65), "amarillo": (0.72, 0.88), "rojo": (0.92, 0.95)}
OBJETIVOS = (0.20, 0.55, 0.80, 0.40, 0.95, 0.65, 0.85, 0.30, 0.50)  # cíclico por nivel
MARGEN_CARGA = 0.04


def perfil_de(objetivo: float) -> str:
    return "rojo" if objetivo > 0.9 else "amarillo" if objetivo >= 0.7 else "verde"


@dataclass(frozen=True)
class ProdSim:
    peso: float
    vol: float
    zona: int
    decimales: bool


@dataclass
class NivelSim:
    cap_kg: float
    cap_m3: float
    zona: int
    objetivo: float
    kg: float = 0.0
    m3: float = 0.0

    @property
    def perfil(self) -> str:
        return perfil_de(self.objetivo)

    @property
    def ocupacion(self) -> float:
        return max(self.kg / self.cap_kg, self.m3 / self.cap_m3)


@dataclass(frozen=True)
class Evento:
    tipo: str  # ENTRADA | SALIDA | TRASLADO
    producto: int
    cantidad: float
    origen: int | None
    destino: int | None
    carga: bool  # True = carga inicial; False = operación diaria


@dataclass
class Plan:
    rng: random.Random
    productos: list[ProdSim]
    niveles: list[NivelSim]
    eventos: list[Evento] = field(default_factory=list)
    stock: dict[tuple[int, int], float] = field(default_factory=dict)
    totales: list[float] = field(init=False)
    por_zona: dict[int, list[int]] = field(init=False)
    _acum: list[float] = field(init=False)
    _por_prod: dict[int, set[int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.totales = [0.0] * len(self.productos)
        self.por_zona = {}
        for i, n in enumerate(self.niveles):
            self.por_zona.setdefault(n.zona, []).append(i)
        orden = list(range(len(self.productos)))
        self.rng.shuffle(orden)  # el rango de rotación (ABC) no depende del orden del catálogo
        pesos = [0.0] * len(orden)
        for rango, i in enumerate(orden):
            pesos[i] = 1.0 / (rango + 1) ** 0.8
        self._acum = list(accumulate(pesos))

    # --- Estado ---

    def _cantidad(self, p: int, valor: float, *, techo: bool = False) -> float:
        paso = 0.5 if self.productos[p].decimales else 1.0
        redondeo = math.ceil if techo else math.floor
        return redondeo(valor / paso) * paso

    def _mover(self, p: int, ni: int, q: float) -> None:
        prod, nivel = self.productos[p], self.niveles[ni]
        nivel.kg += q * prod.peso
        nivel.m3 += q * prod.vol
        self.stock[(p, ni)] = self.stock.get((p, ni), 0.0) + q
        if self.stock[(p, ni)] <= 0:
            del self.stock[(p, ni)]
            self._por_prod[p].discard(ni)
        else:
            self._por_prod.setdefault(p, set()).add(ni)

    def _lineas(self, p: int) -> list[int]:
        return sorted(self._por_prod.get(p, ()))

    def _hueco(self, p: int, ni: int, tope: float) -> float:
        prod, n = self.productos[p], self.niveles[ni]
        return max(
            0.0, min((tope * n.cap_kg - n.kg) / prod.peso, (tope * n.cap_m3 - n.m3) / prod.vol)
        )

    def _registrar(
        self, tipo: str, p: int, q: float, o: int | None, d: int | None, carga: bool
    ) -> None:
        if o is not None:
            self._mover(p, o, -q)
            self.totales[p] -= q
        if d is not None:
            self._mover(p, d, q)
            self.totales[p] += q
        self.eventos.append(Evento(tipo, p, q, o, d, carga))

    def _producto(self) -> int:
        return self.rng.choices(range(len(self.productos)), cum_weights=self._acum)[0]

    # --- Carga inicial ---

    def cargar_nivel(self, ni: int) -> None:
        n = self.niveles[ni]
        candidatos = [p for p, prod in enumerate(self.productos) if prod.zona == n.zona]
        for intento in range(14):
            if n.objetivo <= 0 or n.ocupacion >= n.objetivo - MARGEN_CARGA:
                return
            p = self.rng.choice(candidatos)
            fraccion = 1.0 if intento >= 4 else self.rng.uniform(0.4, 1.0)
            q = self._cantidad(p, self._hueco(p, ni, n.objetivo) * fraccion)
            if q > 0:
                self._registrar("ENTRADA", p, q, None, ni, True)

    # --- Operación diaria ---

    def _operar(self) -> bool:
        tipo = self.rng.choices(("SALIDA", "ENTRADA", "TRASLADO"), weights=(55, 25, 20))[0]
        p = self._producto()
        if tipo == "ENTRADA":
            return self._entrada(p)
        lineas = [ni for ni in self._lineas(p) if self.niveles[ni].perfil != "rojo"]
        if not lineas:
            return False
        return (self._salida if tipo == "SALIDA" else self._traslado)(p, self.rng.choice(lineas))

    def _entrada(self, p: int) -> bool:
        candidatos = [
            ni for ni in self.por_zona[self.productos[p].zona] if self.niveles[ni].perfil != "rojo"
        ]
        propios = [ni for ni in self._lineas(p) if ni in candidatos]
        ni = self.rng.choice(propios if propios and self.rng.random() < 0.5 else candidatos)
        q = self._cantidad(
            p, self._hueco(p, ni, BANDAS[self.niveles[ni].perfil][1]) * self.rng.uniform(0.1, 0.6)
        )
        if q <= 0:
            return False
        self._registrar("ENTRADA", p, q, None, ni, False)
        return True

    def _salida(self, p: int, ni: int) -> bool:
        linea = self.stock[(p, ni)]
        q = min(linea, self._cantidad(p, linea * self.rng.uniform(0.2, 0.8), techo=True))
        n, prod = self.niveles[ni], self.productos[p]
        despues = max((n.kg - q * prod.peso) / n.cap_kg, (n.m3 - q * prod.vol) / n.cap_m3)
        if q <= 0 or despues < BANDAS[n.perfil][0]:
            return False
        self._registrar("SALIDA", p, q, ni, None, False)
        return True

    def _traslado(self, p: int, origen: int) -> bool:
        n, prod = self.niveles[origen], self.productos[p]
        destinos = [
            ni
            for ni in self.por_zona[prod.zona]
            if ni != origen and self.niveles[ni].perfil != "rojo"
        ]
        destino = self.rng.choice(destinos)
        q = min(
            self.stock[(p, origen)],
            self._cantidad(p, self.stock[(p, origen)] * self.rng.uniform(0.3, 1.0), techo=True),
        )
        despues = max((n.kg - q * prod.peso) / n.cap_kg, (n.m3 - q * prod.vol) / n.cap_m3)
        if (
            q <= 0
            or despues < BANDAS[n.perfil][0]
            or q > self._hueco(p, destino, BANDAS[self.niveles[destino].perfil][1])
        ):
            return False
        self._registrar("TRASLADO", p, q, origen, destino, False)
        return True

    def generar(self, total_movimientos: int) -> None:
        """Carga inicial de todos los niveles y luego operación hasta `total_movimientos`."""
        for ni in range(len(self.niveles)):
            self.cargar_nivel(ni)
        intentos = 0
        while len(self.eventos) < total_movimientos and intentos < total_movimientos * 60:
            intentos += 1
            self._operar()
