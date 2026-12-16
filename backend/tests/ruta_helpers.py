"""Layouts armados a mano y utilidades para las pruebas de la ruta y la búsqueda 3D."""

import itertools
import math
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.models.estante import Estante
from app.models.modelo3d import Modelo3D
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.zona import Zona
from app.schemas.layout import Layout
from app.services import ruta_service

SIN_LAYOUT = (
    "Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta."
)
SIN_CAMINO = "No se encontró una ruta por los pasillos"


def estante_manual(
    estante_id: int,
    x: float,
    z: float,
    niveles: list[int],
    rotacion: int = 0,
    largo: float = 2,
    fondo: float = 1,
    pasillo_id: int = 1,
) -> dict[str, Any]:
    return {
        "id": estante_id,
        "pasillo_id": pasillo_id,
        "x": x,
        "z": z,
        "largo": largo,
        "fondo": fondo,
        "rotacion": rotacion,
        "niveles": [
            {"nivel_id": n, "numero": k, "y": k - 1, "alto": 1} for k, n in enumerate(niveles, 1)
        ],
    }


def pasillo_manual(
    pasillo_id: int, x1: float, z1: float, x2: float, z2: float, ancho: float = 2
) -> dict[str, Any]:
    return {"id": pasillo_id, "zona_id": 1, "x1": x1, "z1": z1, "x2": x2, "z2": z2, "ancho": ancho}


def layout_manual(
    pasillos: list[dict[str, Any]],
    estantes: list[dict[str, Any]],
    largo: float = 10,
    ancho: float = 6,
    entrada: tuple[float, float] = (0, 3),
) -> Layout:
    return Layout.model_validate(
        {
            "version": 1,
            "almacen": {
                "largo": largo,
                "ancho": ancho,
                "alto": 5,
                "entrada": {"x": entrada[0], "z": entrada[1]},
            },
            "zonas": [{"id": 1, "codigo": "A", "x": 0, "z": 0, "largo": largo, "ancho": ancho}],
            "pasillos": pasillos,
            "estantes": estantes,
        }
    )


def pasillo_central() -> Layout:
    """10 x 6 m, entrada (0, 3); pasillo z 2-4 con E1 (nivel 1, al sur) y E2 (nivel 2, al norte)."""
    return layout_manual(
        [pasillo_manual(1, 1, 3, 9, 3)],
        [
            estante_manual(1, 5, 1.5, [1], rotacion=0),  # caja x 4-6, z 1-2; frente +z
            estante_manual(2, 5, 4.5, [2], rotacion=180),  # caja x 4-6, z 4-5; frente -z
        ],
    )


def publicar_layout(db: Session, layout: Layout, admin_id: int) -> Modelo3D:
    """Inserta el layout como publicado (sin pasar por la propuesta ni la validación RN-10)."""
    ahora = datetime.now(UTC)
    fila = Modelo3D(
        version=layout.version,
        estado="publicado",
        layout=layout.model_dump(),
        valido=True,
        errores=[],
        advertencias=[],
        origen="manual",
        estructura_hash="x" * 64,
        creado_por=admin_id,
        publicado_por=admin_id,
        publicado_en=ahora,
    )
    db.add(fila)
    db.commit()
    return fila


def segmentos_cruzan_estantes(puntos: list[tuple[float, float]], layout: Layout) -> bool:
    """True si algún trazo de la ruta entra en la huella (abierta) de un estante."""
    cajas = [ruta_service.huella(e) for e in layout.estantes]
    for (ax, az), (bx, bz) in itertools.pairwise(puntos):
        pasos = max(1, math.ceil(math.dist((ax, az), (bx, bz)) / 0.02))
        for k in range(pasos + 1):
            x, z = ax + (bx - ax) * k / pasos, az + (bz - az) * k / pasos
            if any(c.x0 + 1e-6 < x < c.x1 - 1e-6 and c.z0 + 1e-6 < z < c.z1 - 1e-6 for c in cajas):
                return True
    return False


def largo_de(puntos: list[tuple[float, float]]) -> float:
    return sum(math.dist(a, b) for a, b in itertools.pairwise(puntos))


def crear_niveles_en_bd(db: Session, cantidad: int, por_estante: int = 5) -> None:
    """Niveles con id 1..cantidad (la ruta solo comprueba que existan) en una cadena mínima."""
    zona = Zona(codigo="Z", nombre="Zona Z")
    db.add(zona)
    db.flush()
    pasillo = Pasillo(zona_id=zona.id, codigo="P")
    db.add(pasillo)
    db.flush()
    estantes = [
        Estante(pasillo_id=pasillo.id, codigo=f"E{i}", largo_m=2, fondo_m=1, alto_m=5)
        for i in range(cantidad // por_estante)
    ]
    db.add_all(estantes)
    db.flush()
    db.add_all(
        Nivel(
            id=i * por_estante + k,
            estante_id=e.id,
            numero=k,
            alto_m=1,
            capacidad_kg=Decimal(1),
            capacidad_m3=Decimal(1),
        )
        for i, e in enumerate(estantes)
        for k in range(1, por_estante + 1)
    )
    db.commit()
