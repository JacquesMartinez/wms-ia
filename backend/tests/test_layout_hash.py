"""estructura_hash (almacen-3d.md, sección 5; AC-71, P-22)."""

import copy
import re
from collections.abc import Callable
from typing import Any

import pytest

from app.services.layout_validacion import calcular_estructura_hash
from tests.layout_helpers import estructura_demo, pasillos_de


def estantes_de(e: dict[str, Any]) -> list[dict[str, Any]]:
    return [x for p in pasillos_de(e) for x in p["estantes"]]


def test_hash_es_sha256_en_hexadecimal() -> None:
    assert re.fullmatch(r"[0-9a-f]{64}", calcular_estructura_hash(estructura_demo()))


def test_mismo_hash_con_las_listas_en_otro_orden_y_con_decimales_equivalentes() -> None:
    base = estructura_demo()
    otra = estructura_demo()
    otra["zonas"].reverse()
    for p in pasillos_de(otra):
        p["estantes"].reverse()
        for e in p["estantes"]:
            e["niveles"].reverse()
    estantes_de(otra)[0]["largo_m"] = 3.50  # 3.5 == 3.50
    otra["almacen"]["largo"] = 40.0  # 40 == 40.0
    assert calcular_estructura_hash(otra) == calcular_estructura_hash(base)


def _cambios() -> dict[str, Callable[[dict[str, Any]], None]]:
    def nivel(e: dict[str, Any]) -> dict[str, Any]:
        return estantes_de(e)[0]["niveles"][0]

    return {
        "almacen.largo": lambda e: e["almacen"].update(largo=41),
        "almacen.ancho": lambda e: e["almacen"].update(ancho=26),
        "almacen.alto": lambda e: e["almacen"].update(alto=9),
        "almacen.entrada_x": lambda e: e["almacen"]["entrada"].update(x=1),
        "almacen.entrada_z": lambda e: e["almacen"]["entrada"].update(z=13),
        "zona.codigo": lambda e: e["zonas"][0].update(codigo="Q"),
        "pasillo.ancho": lambda e: pasillos_de(e)[0].update(ancho_m=3.5),
        "pasillo.zona": lambda e: e["zonas"][1]["pasillos"].append(e["zonas"][0]["pasillos"].pop()),
        "estante.largo": lambda e: estantes_de(e)[0].update(largo_m=3.6),
        "estante.fondo": lambda e: estantes_de(e)[0].update(fondo_m=1.1),
        "estante.alto": lambda e: estantes_de(e)[0].update(alto_m=3.1),
        "nivel.numero": lambda e: nivel(e).update(numero=9),
        "nivel.alto": lambda e: nivel(e).update(alto_m=1.1),
        "nivel.capacidad_kg": lambda e: nivel(e).update(capacidad_kg=1300),
        "nivel.capacidad_m3": lambda e: nivel(e).update(capacidad_m3=3.5),
        "nivel.desactivado": lambda e: estantes_de(e)[0]["niveles"].pop(),
        "estante.sin_niveles": lambda e: estantes_de(e)[0].update(niveles=[]),
        "zona.nueva": lambda e: e["zonas"].append(
            {"id": 9, "codigo": "Z", "nombre": "Nueva", "pasillos": []}
        ),
    }


@pytest.mark.parametrize("campo", list(_cambios()))
def test_ac_71_el_hash_cambia_con_cada_campo_de_la_estructura(campo: str) -> None:
    base = estructura_demo()
    cambiada = copy.deepcopy(base)
    _cambios()[campo](cambiada)
    assert calcular_estructura_hash(cambiada) != calcular_estructura_hash(base)


def test_el_hash_ignora_nombres_codigos_de_pasillo_y_estante() -> None:
    base = estructura_demo()
    otra = estructura_demo()
    otra["zonas"][0]["nombre"] = "Otro nombre"
    pasillos_de(otra)[0]["codigo"] = "PX"
    estantes_de(otra)[0]["codigo"] = "EX"
    assert calcular_estructura_hash(otra) == calcular_estructura_hash(base)


def test_estructura_sin_almacen_no_rompe_el_hash() -> None:
    estructura = estructura_demo()
    estructura["almacen"] = None
    assert len(calcular_estructura_hash(estructura)) == 64
