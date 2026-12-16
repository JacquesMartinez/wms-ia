"""Consultas de solo lectura que exponen las herramientas MCP (api.md, "Herramientas MCP").

Reutilizan los servicios existentes (stock, ocupación, productos, reportes, movimientos) y solo
devuelven JSON simple. Ninguna escribe ni recibe SQL, nombres de tabla o filtros libres (AC-40).
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.almacen import Almacen
from app.models.configuracion import Configuracion
from app.models.estante import Estante
from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.zona import Zona
from app.services import (
    dashboard_service,
    movimiento_service,
    ocupacion_service,
    reportes_service,
    ruta_service,
    stock_service,
    ubicacion_service,
)
from app.services.producto_service import STOCK_SQ, condicion_texto
from app.services.rutas import rutas_niveles

LIMITE_MAXIMO = 50
DIAS_MAXIMOS = 90
VENTANA_POR_DEFECTO = 30
FACTOR_POR_DEFECTO = Decimal(2)
PCT_CLASE_A = Decimal("0.2")
PCT_CLASE_B = Decimal("0.5")  # A (20 %) + B (30 %)
NO_ENCONTRADO: dict[str, Any] = {"encontrado": False}


def _limite(valor: int) -> int:
    return max(1, min(int(valor), LIMITE_MAXIMO))


def _num(valor: Decimal | float) -> int | float:
    """Decimal -> número JSON; los enteros no llevan decimales (12.000 -> 12)."""
    decimal = Decimal(str(valor))
    return int(decimal) if decimal == decimal.to_integral_value() else float(decimal)


def _flt(valor: Decimal) -> float:
    return float(valor)


def buscar_productos(db: Session, texto: str, limite: int = 10) -> list[dict[str, Any]]:
    """Productos activos por SKU o parte del nombre (AC-29), con su stock total."""
    texto = texto.strip()
    if not texto:
        return []
    filas = db.execute(
        select(Producto, STOCK_SQ.label("stock_total"))
        .where(Producto.activo.is_(True), condicion_texto(texto))
        .order_by(Producto.sku)
        .limit(_limite(limite))
    ).all()
    return [
        {
            "id": p.id,
            "sku": p.sku,
            "nombre": p.nombre,
            "categoria": p.categoria,
            "unidad_medida": p.unidad_medida,
            "stock_total": _num(total),
            "stock_minimo": _num(p.stock_minimo),
        }
        for p, total in filas
    ]


def stock_producto(db: Session, producto_id: int | None, sku: str | None) -> dict[str, Any]:
    """Total y ubicaciones exactas de un producto (AC-38)."""
    if producto_id is None and not (sku and sku.strip()):
        raise ValueError("Indique producto_id o sku")
    if producto_id is not None:
        producto = db.get(Producto, producto_id)
    else:
        producto = db.scalar(select(Producto).where(Producto.sku == (sku or "").strip().upper()))
    if producto is None:
        return dict(NO_ENCONTRADO)
    stock = stock_service.stock_de_producto(db, producto)
    return {
        "producto": {"id": producto.id, "sku": producto.sku, "nombre": producto.nombre},
        "total": _num(stock.total),
        "ubicaciones": [
            {**u.model_dump(exclude={"cantidad"}), "cantidad": _num(u.cantidad)}
            for u in stock.ubicaciones
        ],
    }


def productos_bajo_minimo(db: Session, limite: int = 50) -> dict[str, Any]:
    """Productos con stock total < stock_minimo y cantidad sugerida a reponer (RN-06)."""
    fila = db.get(Configuracion, 1)  # lectura pura: si falta la fila, valor por defecto en memoria
    reporte = reportes_service.reposicion(
        db, fila.factor_reposicion if fila is not None else FACTOR_POR_DEFECTO
    )
    return {
        "factor": _num(reporte.factor),
        "productos": [
            {
                "sku": f.sku,
                "nombre": f.nombre,
                "stock_total": _num(f.stock_total),
                "stock_minimo": _num(f.stock_minimo),
                "cantidad_sugerida": _num(f.cantidad_sugerida),
            }
            for f in reporte.filas[: _limite(limite)]
        ],
    }


def ocupacion_almacen(db: Session) -> dict[str, Any]:
    """Ocupación general y por zona (RN-11), la zona más llena primero."""
    general, zonas = dashboard_service.ocupaciones(db)
    por_zona = sorted(zonas, key=lambda z: (-z.pct, z.zona.codigo))
    return {
        "general": general.model_dump(mode="json"),
        "zonas": [
            {
                "codigo": z.zona.codigo,
                "nombre": z.zona.nombre,
                **z.model_dump(mode="json", exclude={"zona"}),
            }
            for z in por_zona
        ],
    }


def ocupacion_nivel(db: Session, nivel_id: int) -> dict[str, Any]:
    """Capacidad, carga, % de ocupación, color y contenido de un nivel."""
    if db.get(Nivel, nivel_id) is None:
        return dict(NO_ENCONTRADO)
    detalle = ubicacion_service.detalle_nivel(db, nivel_id)
    return {
        "nivel_id": nivel_id,
        "ruta": detalle.nivel.ruta,
        "capacidad_kg": _num(detalle.nivel.capacidad_kg),
        "capacidad_m3": _num(detalle.nivel.capacidad_m3),
        "carga_kg": _flt(detalle.carga_kg),
        "carga_m3": _flt(detalle.carga_m3),
        "ocupacion_pct": _flt(detalle.ocupacion_pct),
        "color": detalle.color,
        "contenido": [
            {"sku": c.producto.sku, "nombre": c.producto.nombre, "cantidad": _num(c.cantidad)}
            for c in detalle.contenido
        ],
    }


def movimientos_recientes(
    db: Session,
    producto_id: int | None = None,
    nivel_id: int | None = None,
    tipo: str | None = None,
    dias: int = 7,
    limite: int = 20,
) -> list[dict[str, Any]]:
    """Historial reciente (más nuevo primero), acotado a `dias` (máx. 90) y `limite` (máx. 50)."""
    desde = datetime.now(UTC) - timedelta(days=max(1, min(int(dias), DIAS_MAXIMOS)))
    pagina = movimiento_service.listar(
        db,
        movimiento_service.Filtros(
            producto_id=producto_id, nivel_id=nivel_id, tipo=tipo, desde=desde
        ),
        pagina=1,
        tamano=_limite(limite),
    )
    return [
        {
            "id": m.id,
            "tipo": m.tipo,
            "sku": m.producto.sku,
            "cantidad": _num(m.cantidad),
            "origen": m.origen.ruta if m.origen else None,
            "destino": m.destino.ruta if m.destino else None,
            "usuario": m.usuario.username,
            "fecha": m.fecha.isoformat(),
        }
        for m in pagina.items
    ]


def _ventana_dias(db: Session) -> int:
    """Ventana de rotación; lectura pura (no crea la fila de configuración, P-20)."""
    fila = db.get(Configuracion, 1)
    return fila.ventana_rotacion_dias if fila is not None else VENTANA_POR_DEFECTO


def _clase_abc(salidas: Decimal, conteos: list[Decimal]) -> str:
    """A = 20 % superior (por unidades salidas) de los productos con salidas, B = 30 % siguiente, C = resto (P-16)."""
    if salidas <= 0 or not conteos:
        return "C"
    posicion = sum(1 for c in conteos if c > salidas)  # los empates comparten clase
    if posicion < len(conteos) * PCT_CLASE_A:
        return "A"
    return "B" if posicion < len(conteos) * PCT_CLASE_B else "C"


def rotacion_producto(db: Session, producto_id: int) -> dict[str, Any]:
    """Clase ABC por unidades salidas (suma de `cantidad` de SALIDA) en la ventana `configuracion.ventana_rotacion_dias`."""
    if db.get(Producto, producto_id) is None:
        return dict(NO_ENCONTRADO)
    ventana = _ventana_dias(db)
    desde = datetime.now(UTC) - timedelta(days=ventana)
    conteos = dict(
        db.execute(
            select(Movimiento.producto_id, func.sum(Movimiento.cantidad))
            .where(Movimiento.tipo == "SALIDA", Movimiento.fecha >= desde)
            .group_by(Movimiento.producto_id)
        ).all()
    )
    salidas = Decimal(conteos.get(producto_id, 0))
    return {
        "producto_id": producto_id,
        "ventana_rotacion_dias": ventana,
        "salidas_periodo": _num(salidas),  # unidades salidas en la ventana
        "clase": _clase_abc(salidas, list(conteos.values())),
    }


def candidatos_niveles(db: Session, producto_id: int, cantidad: Decimal) -> list[dict[str, Any]]:
    """TODOS los niveles activos donde cabe la cantidad (RN-03), ordenados por número de nivel.

    Fuente única de `niveles_disponibles` (MCP) y del ranking de `sugerencia_service`; cada fila
    incluye además `numero` (número de nivel). Solo lectura.
    """
    producto = db.get(Producto, producto_id)
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero")
    if producto is None:
        return []
    cargas = ocupacion_service.cargas_por_nivel(db)
    cero = ocupacion_service.CERO
    extra_kg, extra_m3 = cantidad * producto.peso_kg, cantidad * producto.volumen_m3
    filas = db.execute(
        select(Nivel, Zona.codigo)
        .join(Estante, Estante.id == Nivel.estante_id)
        .join(Pasillo, Pasillo.id == Estante.pasillo_id)
        .join(Zona, Zona.id == Pasillo.zona_id)
        .where(Nivel.activo.is_(True))
    ).all()
    rutas = rutas_niveles(db, [n.id for n, _ in filas])
    candidatos = []
    for nivel, zona in filas:
        kg, m3 = cargas.get(nivel.id, (cero, cero))
        if kg + extra_kg > nivel.capacidad_kg or m3 + extra_m3 > nivel.capacidad_m3:
            continue
        pct, _ = ocupacion_service.calcular_ocupacion(nivel, kg + extra_kg, m3 + extra_m3)
        candidatos.append(
            {
                "nivel_id": nivel.id,
                "ruta": rutas[nivel.id],
                "zona": zona,
                "capacidad_libre_kg": _flt(nivel.capacidad_kg - kg),
                "capacidad_libre_m3": _flt(nivel.capacidad_m3 - m3),
                "ocupacion_resultante_pct": _flt(pct),
                # Metros por los pasillos desde la entrada; null sin layout publicado (abajo).
                "distancia_entrada_m": None,
                "numero": nivel.numero,
            }
        )
    candidatos.sort(key=lambda c: (c["numero"], c["ocupacion_resultante_pct"], c["nivel_id"]))
    _poner_distancias(db, candidatos)
    return candidatos


def _poner_distancias(db: Session, candidatos: list[dict[str, Any]]) -> None:
    """`distancia_entrada_m` real (P-14) con UN recorrido desde la entrada para todos los niveles.

    Sin layout publicado queda `null`; con layout, `null` también para un nivel que no se dibuja o
    al que no se llega por los pasillos.
    """
    distancias = ruta_service.distancias_entrada(db, [c["nivel_id"] for c in candidatos])
    if distancias is None:
        return
    for c in candidatos:
        c["distancia_entrada_m"] = distancias.get(c["nivel_id"])


def niveles_disponibles(
    db: Session, producto_id: int, cantidad: Decimal, limite: int = 10
) -> list[dict[str, Any]]:
    """Niveles activos donde cabe TODA la cantidad en kg y m³ (RN-03); solo propone, no mueve."""
    candidatos = candidatos_niveles(db, producto_id, cantidad)
    return [{k: v for k, v in c.items() if k != "numero"} for c in candidatos[: _limite(limite)]]


def estructura_almacen(db: Session) -> dict[str, Any]:
    """Medidas del almacén y su jerarquía zona > pasillo > estante > nivel activo (AC-54)."""
    almacen = db.get(Almacen, 1)
    return {
        "almacen": None
        if almacen is None
        else {
            "largo": _num(almacen.largo_m),
            "ancho": _num(almacen.ancho_m),
            "alto": _num(almacen.alto_m),
            "entrada": {"x": _num(almacen.entrada_x), "z": _num(almacen.entrada_z)},
        },
        "zonas": [
            {
                "id": z.id,
                "codigo": z.codigo,
                "nombre": z.nombre,
                "pasillos": [
                    {
                        "id": p.id,
                        "codigo": p.codigo,
                        "ancho_m": _num(p.ancho_m),
                        "estantes": [
                            {
                                "id": e.id,
                                "codigo": e.codigo,
                                "largo_m": _num(e.largo_m),
                                "fondo_m": _num(e.fondo_m),
                                "alto_m": _num(e.alto_m),
                                "niveles": [
                                    {
                                        "nivel_id": n.id,
                                        "numero": n.numero,
                                        "alto_m": _num(n.alto_m),
                                        "capacidad_kg": _num(n.capacidad_kg),
                                        "capacidad_m3": _num(n.capacidad_m3),
                                    }
                                    for n in e.niveles
                                    if n.activo
                                ],
                            }
                            for e in p.estantes
                        ],
                    }
                    for p in z.pasillos
                ],
            }
            for z in ubicacion_service.arbol(db)
        ],
    }
