"""Generador determinista en grilla del layout 3D (specs/almacen-3d.md, sección 6.4).

Función pura: a partir de la estructura registrada coloca zonas en columnas desde la franja de la
entrada, dos filas por pasillo (estantes pegados a su pasillo) y centra el conjunto en z. Siempre
devuelve un layout; si la estructura no cabe, `validar_layout` informa `FUERA_DE_LIMITES`.
"""

from typing import Any

from app.schemas.layout import Layout

MARGEN_ENTRADA = 2.0
HOLGURA = 0.5
SEP = 0.5
ZONA_MIN = 1.0


def r3(valor: float) -> float:
    return round(float(valor), 3)


def niveles_con_y(estante: dict[str, Any]) -> list[dict[str, Any]]:
    """Niveles activos por número con la `y` de su base acumulada (sección 3.1)."""
    salida, y = [], 0.0
    for n in sorted(estante["niveles"], key=lambda n: n["numero"]):
        salida.append(
            {"nivel_id": n["nivel_id"], "numero": n["numero"], "y": r3(y), "alto": r3(n["alto_m"])}
        )
        y += float(n["alto_m"])
    return salida


def _por_id(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(items, key=lambda i: i["id"])


def _fila(pasillo: dict[str, Any]) -> float:
    estantes = pasillo["estantes"]
    return sum(e["largo_m"] for e in estantes) + SEP * max(0, len(estantes) - 1)


def _fondo(pasillo: dict[str, Any]) -> float:
    return max((e["fondo_m"] for e in pasillo["estantes"]), default=0.0)


def _banda(pasillo: dict[str, Any]) -> float:
    return _fondo(pasillo) + pasillo["ancho_m"]


def _ancho_x(zona: dict[str, Any]) -> float:
    return max([ZONA_MIN] + [_fila(p) for p in zona["pasillos"]]) + 2 * HOLGURA


def _prof(zona: dict[str, Any]) -> float:
    return sum(_banda(p) for p in zona["pasillos"]) or ZONA_MIN


def _estantes_pasillo(pasillo: dict[str, Any], x0: float, zb: float) -> list[dict[str, Any]]:
    salida, cursor, fondo = [], x0 + HOLGURA, _fondo(pasillo)
    for e in pasillo["estantes"]:
        salida.append(
            {
                "id": e["id"],
                "pasillo_id": pasillo["id"],
                "x": r3(cursor + e["largo_m"] / 2),
                "z": r3(zb + fondo - e["fondo_m"] / 2),
                "largo": r3(e["largo_m"]),
                "fondo": r3(e["fondo_m"]),
                "rotacion": 0,
                "niveles": niveles_con_y(e),
            }
        )
        cursor += e["largo_m"] + SEP
    return salida


def generar_determinista(estructura: dict[str, Any], version: int = 1) -> Layout:
    """Layout en grilla de la estructura registrada (`consultas_ia.estructura_almacen`)."""
    alm = estructura["almacen"]
    zonas_src = _por_id(estructura["zonas"])
    z_ini = max(0.0, (alm["ancho"] - max((_prof(z) for z in zonas_src), default=0.0)) / 2)
    zonas, pasillos, estantes = [], [], []
    x0 = MARGEN_ENTRADA
    for zona in zonas_src:
        ancho_x = _ancho_x(zona)
        zonas.append(
            {
                "id": zona["id"],
                "codigo": zona["codigo"],
                "x": r3(x0),
                "z": r3(z_ini),
                "largo": r3(ancho_x),
                "ancho": r3(_prof(zona)),
            }
        )
        zb = z_ini
        for pasillo in _por_id(zona["pasillos"]):
            pasillo = {**pasillo, "estantes": _por_id(pasillo["estantes"])}
            zc = zb + _fondo(pasillo) + pasillo["ancho_m"] / 2
            pasillos.append(
                {
                    "id": pasillo["id"],
                    "zona_id": zona["id"],
                    "x1": r3(x0),
                    "z1": r3(zc),
                    "x2": r3(x0 + ancho_x),
                    "z2": r3(zc),
                    "ancho": r3(pasillo["ancho_m"]),
                }
            )
            estantes += _estantes_pasillo(pasillo, x0, zb)
            zb += _banda(pasillo)
        x0 += ancho_x
    return Layout.model_validate(
        {
            "version": version,
            "almacen": {
                "largo": r3(alm["largo"]),
                "ancho": r3(alm["ancho"]),
                "alto": r3(alm["alto"]),
                "entrada": {"x": r3(alm["entrada"]["x"]), "z": r3(alm["entrada"]["z"])},
            },
            "zonas": zonas,
            "pasillos": pasillos,
            "estantes": estantes,
        }
    )
