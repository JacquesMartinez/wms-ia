"""Datos compartidos por las pruebas del layout 3D (sin BD)."""

import copy
from decimal import Decimal
from typing import Any

from app.schemas.layout import Layout
from app.services.layout_generador import generar_determinista

MINIMO = Decimal("2.5")


def estructura_demo() -> dict[str, Any]:
    """Misma estructura del seed: 3 zonas x 2 pasillos x 3 estantes x 3 niveles (54), 40x25x8 m."""
    estante_id = nivel_id = pasillo_id = 0
    zonas = []
    for zi, codigo in enumerate("ABC", start=1):
        pasillos = []
        for pi in (1, 2):
            pasillo_id += 1
            estantes = []
            for ei in (1, 2, 3):
                estante_id += 1
                niveles = []
                for numero in (1, 2, 3):
                    nivel_id += 1
                    niveles.append(
                        {
                            "nivel_id": nivel_id,
                            "numero": numero,
                            "alto_m": 1,
                            "capacidad_kg": 1200,
                            "capacidad_m3": 3,
                        }
                    )
                estantes.append(
                    {
                        "id": estante_id,
                        "codigo": f"E{ei}",
                        "largo_m": 3.5,
                        "fondo_m": 1,
                        "alto_m": 3,
                        "niveles": niveles,
                    }
                )
            pasillos.append(
                {"id": pasillo_id, "codigo": f"P{pi}", "ancho_m": 3, "estantes": estantes}
            )
        zonas.append({"id": zi, "codigo": codigo, "nombre": f"Zona {codigo}", "pasillos": pasillos})
    return {
        "almacen": {"largo": 40, "ancho": 25, "alto": 8, "entrada": {"x": 0, "z": 12}},
        "zonas": zonas,
    }


def layout_demo() -> Layout:
    return generar_determinista(estructura_demo())


def con(layout: Layout, cambiar: Any) -> Layout:
    """Copia del layout modificada por `cambiar(dict)` y revalidada con Pydantic."""
    datos = copy.deepcopy(layout.model_dump())
    cambiar(datos)
    return Layout.model_validate(datos)


def estante(datos: dict[str, Any], estante_id: int) -> dict[str, Any]:
    return next(e for e in datos["estantes"] if e["id"] == estante_id)


def pasillos_de(estructura: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for z in estructura["zonas"] for p in z["pasillos"]]
