"""Validación RN-10 del layout 3D y huella de la estructura (specs/almacen-3d.md, secciones 4 y 5).

Funciones puras, sin BD: reciben el dict de `consultas_ia.estructura_almacen`.
"""

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.schemas.layout import CodigoProblema, EstanteLayout, Layout, PasilloLayout, ProblemaLayout

TOL = 0.001
Caja = tuple[float, float, float, float]  # xmin, xmax, zmin, zmax


@dataclass
class ResultadoValidacion:
    errores: list[ProblemaLayout] = field(default_factory=list)
    advertencias: list[ProblemaLayout] = field(default_factory=list)

    @property
    def valido(self) -> bool:
        return not self.errores


def _n(valor: float) -> str:
    """Número sin ceros sobrantes: 3.5, 12."""
    texto = f"{round(valor, 3):.3f}".rstrip("0").rstrip(".")
    return "0" if texto in ("", "-0") else texto


def _problema(codigo: CodigoProblema, mensaje: str, **ids: int | None) -> ProblemaLayout:
    return ProblemaLayout(codigo=codigo, mensaje=mensaje, **ids)


def caja_estante(e: EstanteLayout) -> Caja:
    """Huella AABB en planta, respetando la rotación (sección 3.1)."""
    dx, dz = (e.largo, e.fondo) if e.rotacion in (0, 180) else (e.fondo, e.largo)
    return e.x - dx / 2, e.x + dx / 2, e.z - dz / 2, e.z + dz / 2


def rect_pasillo(p: PasilloLayout) -> Caja:
    """Segmento central ensanchado ancho/2 a cada lado, sin prolongarse en las puntas."""
    mitad = p.ancho / 2
    if p.z1 == p.z2:
        return min(p.x1, p.x2), max(p.x1, p.x2), p.z1 - mitad, p.z1 + mitad
    return p.x1 - mitad, p.x1 + mitad, min(p.z1, p.z2), max(p.z1, p.z2)


class _Registro:
    """Índices de la estructura registrada y etiquetas legibles."""

    def __init__(self, estructura: dict[str, Any]) -> None:
        self.almacen = estructura["almacen"]
        self.zonas: dict[int, str] = {}
        self.pasillos: dict[int, tuple[int, str, float]] = {}
        self.estantes: dict[int, tuple[int, str, float]] = {}
        self.niveles: dict[int, tuple[int, int]] = {}
        for z in estructura["zonas"]:
            self.zonas[z["id"]] = z["codigo"]
            for p in z["pasillos"]:
                self.pasillos[p["id"]] = (z["id"], p["codigo"], p["ancho_m"])
                for e in p["estantes"]:
                    self.estantes[e["id"]] = (p["id"], e["codigo"], e["alto_m"])
                    for n in e["niveles"]:
                        self.niveles[n["nivel_id"]] = (e["id"], n["numero"])

    def estante(self, eid: int) -> str:
        if eid not in self.estantes:
            return f"Estante {eid}"
        pid, codigo, _ = self.estantes[eid]
        return f"{self.pasillo_ruta(pid)} › Estante {codigo}"

    def pasillo_ruta(self, pid: int) -> str:
        if pid not in self.pasillos:
            return f"Pasillo {pid}"
        zid, codigo, _ = self.pasillos[pid]
        return f"Zona {self.zonas[zid]} › Pasillo {codigo}"

    def pasillo(self, pid: int) -> str:
        """`P1 de la Zona A`."""
        if pid not in self.pasillos:
            return f"{pid}"
        zid, codigo, _ = self.pasillos[pid]
        return f"{codigo} de la Zona {self.zonas[zid]}"

    def nivel(self, nid: int) -> str:
        eid, numero = self.niveles[nid]
        return f"{nid} ({self.estante(eid)} › Nivel {numero})"


# --- Errores ---


def _errores_niveles(layout: Layout, reg: _Registro) -> list[ProblemaLayout]:
    apariciones: dict[int, list[int]] = defaultdict(list)
    for e in layout.estantes:
        for n in e.niveles:
            apariciones[n.nivel_id].append(e.id)
    faltantes, duplicados, desconocidos, otro = [], [], [], []
    for nid in sorted(reg.niveles):
        if nid not in apariciones:
            msg = f"El nivel {reg.nivel(nid)} no aparece en el layout"
            faltantes.append(_problema("NIVEL_FALTANTE", msg, nivel_id=nid))
    for nid in sorted(apariciones):
        estantes = apariciones[nid]
        if nid not in reg.niveles:
            msg = f"El nivel {nid} no está registrado o está inactivo"
            desconocidos.append(
                _problema("NIVEL_DESCONOCIDO", msg, nivel_id=nid, estante_id=estantes[0])
            )
        elif len(estantes) > 1:
            msg = f"El nivel {reg.nivel(nid)} aparece {len(estantes)} veces en el layout"
            duplicados.append(
                _problema("NIVEL_DUPLICADO", msg, nivel_id=nid, estante_id=estantes[1])
            )
        elif reg.niveles[nid][0] != estantes[0]:
            msg = f"El nivel {reg.nivel(nid)} está dibujado en otro estante (id {estantes[0]})"
            otro.append(
                _problema("NIVEL_EN_OTRO_ESTANTE", msg, nivel_id=nid, estante_id=estantes[0])
            )
    return faltantes + duplicados + desconocidos + otro


def _errores_desconocidos(layout: Layout, reg: _Registro) -> list[ProblemaLayout]:
    salida = []
    for e in sorted(layout.estantes, key=lambda e: e.id):
        if e.id not in reg.estantes:
            salida.append(
                _problema(
                    "ESTANTE_DESCONOCIDO", f"El estante {e.id} no está registrado", estante_id=e.id
                )
            )
    for p in sorted(layout.pasillos, key=lambda p: p.id):
        if p.id not in reg.pasillos:
            salida.append(
                _problema(
                    "PASILLO_DESCONOCIDO", f"El pasillo {p.id} no está registrado", pasillo_id=p.id
                )
            )
    for z in sorted(layout.zonas, key=lambda z: z.id):
        if z.id not in reg.zonas:
            salida.append(
                _problema("ZONA_DESCONOCIDA", f"La zona {z.id} no está registrada", zona_id=z.id)
            )
    return salida


def _salida_planta(caja: Caja, largo: float, ancho: float) -> str | None:
    """Descripción del primer eje en que la caja sale de la planta (x antes que z)."""
    xmin, xmax, zmin, zmax = caja
    if xmin < -TOL or xmax > largo + TOL:
        return f"x de {_n(xmin)} a {_n(xmax)} m (largo {_n(largo)} m)"
    if zmin < -TOL or zmax > ancho + TOL:
        return f"z de {_n(zmin)} a {_n(zmax)} m (ancho {_n(ancho)} m)"
    return None


def _errores_limites(layout: Layout, reg: _Registro) -> list[ProblemaLayout]:
    alm = reg.almacen
    planta, altura = [], []
    for e in sorted(layout.estantes, key=lambda e: e.id):
        salida = _salida_planta(caja_estante(e), alm["largo"], alm["ancho"])
        if salida:
            msg = f"El estante {reg.estante(e.id)} sale del almacén en planta: {salida}"
            planta.append(_problema("FUERA_DE_LIMITES", msg, estante_id=e.id))
        registrado = reg.estantes[e.id][2] if e.id in reg.estantes else 0.0
        total = max([registrado] + [n.y + n.alto for n in e.niveles])
        if total > alm["alto"] + TOL:
            msg = f"El estante {reg.estante(e.id)} mide {_n(total)} m de alto y el almacén {_n(alm['alto'])} m"
            altura.append(_problema("FUERA_DE_LIMITES", msg, estante_id=e.id))
    return planta + altura


def _errores_solapes(layout: Layout, reg: _Registro) -> list[ProblemaLayout]:
    cajas = sorted(((e.id, caja_estante(e)) for e in layout.estantes), key=lambda c: c[1][0])
    pares: list[tuple[int, int, float, float]] = []
    for i, (ida, a) in enumerate(cajas):
        for idb, b in cajas[i + 1 :]:
            if b[0] >= a[1] - TOL:  # ordenadas por xmin: ninguna siguiente se solapa
                break
            dx = min(a[1], b[1]) - max(a[0], b[0])
            dz = min(a[3], b[3]) - max(a[2], b[2])
            if dx > TOL and dz > TOL:
                pares.append((min(ida, idb), max(ida, idb), dx, dz))
    return [
        _problema(
            "SOLAPE_ESTANTES",
            f"Los estantes {reg.estante(a)} y {reg.estante(b)} se solapan ({_n(dx)} × {_n(dz)} m)",
            estante_id=a,
        )
        for a, b, dx, dz in sorted(pares)
    ]


# --- Advertencias ---


def _toca(a: Caja, b: Caja) -> bool:
    """Comparten borde (hueco <= TOL) con solape positivo en el otro eje; una esquina no cuenta."""
    gap_x = max(0.0, a[0] - b[1], b[0] - a[1])
    gap_z = max(0.0, a[2] - b[3], b[2] - a[3])
    solape_x = min(a[1], b[1]) - max(a[0], b[0])
    solape_z = min(a[3], b[3]) - max(a[2], b[2])
    return (gap_x <= TOL and solape_z > TOL) or (gap_z <= TOL and solape_x > TOL)


def _dentro(caja: Caja, largo: float, ancho: float) -> bool:
    return _salida_planta(caja, largo, ancho) is None


def _adv_estantes(layout: Layout, reg: _Registro) -> list[ProblemaLayout]:
    pasillos = {p.id: p for p in layout.pasillos}
    salida = []
    for e in sorted(layout.estantes, key=lambda e: e.id):
        p = pasillos.get(e.pasillo_id)
        if p is not None and not _toca(caja_estante(e), rect_pasillo(p)):
            codigo = reg.pasillos[p.id][1] if p.id in reg.pasillos else str(p.id)
            msg = f"El estante {reg.estante(e.id)} no toca su pasillo {codigo}"
            salida.append(_problema("ESTANTE_SIN_PASILLO", msg, estante_id=e.id, pasillo_id=p.id))
    return salida


def _adv_pasillos(
    layout: Layout, reg: _Registro, minimo: float
) -> tuple[list[ProblemaLayout], list[ProblemaLayout]]:
    angostos, fuera = [], []
    alm = reg.almacen
    for p in sorted(layout.pasillos, key=lambda p: p.id):
        if p.ancho + TOL < minimo:
            msg = (
                f"El pasillo {reg.pasillo(p.id)} mide {_n(p.ancho)} m de ancho, "
                f"menos que el mínimo configurado de {_n(minimo)} m"
            )
            angostos.append(_problema("PASILLO_ANGOSTO", msg, pasillo_id=p.id, zona_id=p.zona_id))
        if not _dentro(rect_pasillo(p), alm["largo"], alm["ancho"]):
            msg = f"El pasillo {reg.pasillo(p.id)} sale del almacén en planta"
            fuera.append(_problema("PASILLO_FUERA_DE_LIMITES", msg, pasillo_id=p.id))
    return angostos, fuera


def _adv_entrada(reg: _Registro) -> list[ProblemaLayout]:
    alm = reg.almacen
    x, z = alm["entrada"]["x"], alm["entrada"]["z"]
    en_borde = any(abs(x - v) <= TOL for v in (0, alm["largo"])) or any(
        abs(z - v) <= TOL for v in (0, alm["ancho"])
    )
    if en_borde:
        return []
    msg = f"La entrada ({_n(x)}, {_n(z)}) no está en el borde del almacén; revise la entrada registrada"
    return [_problema("ENTRADA_FUERA_DE_PERIMETRO", msg)]


def _adv_zonas(layout: Layout, reg: _Registro) -> list[ProblemaLayout]:
    alm = reg.almacen
    return [
        _problema(
            "ZONA_FUERA_DE_LIMITES", f"La zona {z.codigo} sale del almacén en planta", zona_id=z.id
        )
        for z in sorted(layout.zonas, key=lambda z: z.id)
        if not _dentro((z.x, z.x + z.largo, z.z, z.z + z.ancho), alm["largo"], alm["ancho"])
    ]


def validar_layout(
    layout: Layout, estructura: dict[str, Any], ancho_min_pasillo_m: Decimal
) -> ResultadoValidacion:
    """Errores (bloquean, RN-10) y advertencias (P-15) en el orden de la sección 4."""
    reg = _Registro(estructura)
    minimo = float(ancho_min_pasillo_m)
    angostos, pasillos_fuera = _adv_pasillos(layout, reg, minimo)
    return ResultadoValidacion(
        errores=_errores_niveles(layout, reg)
        + _errores_desconocidos(layout, reg)
        + _errores_limites(layout, reg)
        + _errores_solapes(layout, reg),
        advertencias=_adv_estantes(layout, reg)
        + angostos
        + _adv_entrada(reg)
        + pasillos_fuera
        + _adv_zonas(layout, reg),
    )


# --- estructura_hash ---


def _canon_num(valor: Any) -> int | float:
    """Misma conversión que `consultas_ia._num`: entero si no tiene decimales."""
    decimal = Decimal(str(valor))
    return int(decimal) if decimal == decimal.to_integral_value() else float(decimal)


def _canon(estructura: dict[str, Any]) -> dict[str, Any]:
    alm = estructura["almacen"]
    zonas, pasillos, estantes, niveles = [], [], [], []
    for z in estructura["zonas"]:
        zonas.append({"id": z["id"], "codigo": z["codigo"]})
        for p in z["pasillos"]:
            pasillos.append({"id": p["id"], "zona_id": z["id"], "ancho": _canon_num(p["ancho_m"])})
            for e in p["estantes"]:
                estantes.append(
                    {
                        "id": e["id"],
                        "pasillo_id": p["id"],
                        "largo": _canon_num(e["largo_m"]),
                        "fondo": _canon_num(e["fondo_m"]),
                        "alto": _canon_num(e["alto_m"]),
                    }
                )
                niveles += [
                    {
                        "id": n["nivel_id"],
                        "estante_id": e["id"],
                        "numero": n["numero"],
                        "alto": _canon_num(n["alto_m"]),
                        "capacidad_kg": _canon_num(n["capacidad_kg"]),
                        "capacidad_m3": _canon_num(n["capacidad_m3"]),
                    }
                    for n in e["niveles"]
                ]
    return {
        "almacen": None
        if alm is None
        else {
            "largo": _canon_num(alm["largo"]),
            "ancho": _canon_num(alm["ancho"]),
            "alto": _canon_num(alm["alto"]),
            "entrada_x": _canon_num(alm["entrada"]["x"]),
            "entrada_z": _canon_num(alm["entrada"]["z"]),
        },
        "zonas": sorted(zonas, key=lambda i: i["id"]),
        "pasillos": sorted(pasillos, key=lambda i: i["id"]),
        "estantes": sorted(estantes, key=lambda i: i["id"]),
        "niveles": sorted(niveles, key=lambda i: i["id"]),
    }


def calcular_estructura_hash(estructura: dict[str, Any]) -> str:
    """SHA-256 del JSON canónico de la estructura (sin inventario ni configuración, P-22)."""
    texto = json.dumps(
        _canon(estructura), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()
