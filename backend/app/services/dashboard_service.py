"""Alertas de stock mínimo (RN-06) y dashboard (AC-24..AC-28).

Todo se calcula en cada consulta (sin tabla de alertas): una alerta aparece en el GET siguiente a
un movimiento y desaparece cuando el stock total vuelve a ser >= stock_minimo.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.estante import Estante
from app.models.inventario import Inventario
from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.zona import Zona
from app.schemas.comun import ProductoRef
from app.schemas.dashboard import AlertaOut, DashboardOut, Ocupacion, OcupacionZona, ZonaRef
from app.services import movimiento_service, ocupacion_service

RECIENTES = 10
CERO = Decimal(0)


def _pct(carga: Decimal, capacidad: Decimal) -> Decimal:
    if capacidad <= 0:
        return CERO.quantize(Decimal("0.1"))
    return (carga / capacidad * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def ocupacion_de(
    carga_kg: Decimal, cap_kg: Decimal, carga_m3: Decimal, cap_m3: Decimal
) -> Ocupacion:
    """Ocupación de un conjunto de niveles; reutiliza el color de RN-11 / P-11."""
    pct_kg, pct_m3 = _pct(carga_kg, cap_kg), _pct(carga_m3, cap_m3)
    pct = max(pct_kg, pct_m3)
    return Ocupacion(
        carga_kg=carga_kg,
        capacidad_kg=cap_kg,
        pct_kg=pct_kg,
        carga_m3=carga_m3,
        capacidad_m3=cap_m3,
        pct_m3=pct_m3,
        pct=pct,
        color=ocupacion_service.color_ocupacion(pct),  # type: ignore[arg-type]
    )


@dataclass
class _Acum:
    carga_kg: Decimal = CERO
    cap_kg: Decimal = CERO
    carga_m3: Decimal = CERO
    cap_m3: Decimal = CERO

    def sumar(self, kg: Decimal, m3: Decimal, cap_kg: Decimal, cap_m3: Decimal) -> None:
        self.carga_kg += kg
        self.carga_m3 += m3
        self.cap_kg += cap_kg
        self.cap_m3 += cap_m3

    def ocupacion(self) -> Ocupacion:
        return ocupacion_de(self.carga_kg, self.cap_kg, self.carga_m3, self.cap_m3)


def ocupaciones(db: Session) -> tuple[Ocupacion, list[OcupacionZona]]:
    """General y por zona sobre los niveles activos: Σ carga / Σ capacidad (2 consultas)."""
    cargas = ocupacion_service.cargas_por_nivel(db)
    zonas = {z.id: z for z in db.scalars(select(Zona).order_by(Zona.codigo))}
    filas = db.execute(
        select(Nivel.id, Nivel.capacidad_kg, Nivel.capacidad_m3, Pasillo.zona_id)
        .join(Estante, Estante.id == Nivel.estante_id)
        .join(Pasillo, Pasillo.id == Estante.pasillo_id)
        .where(Nivel.activo.is_(True))
    )
    general = _Acum()
    por_zona = {zona_id: _Acum() for zona_id in zonas}
    for nivel_id, cap_kg, cap_m3, zona_id in filas:
        kg, m3 = cargas.get(nivel_id, (CERO, CERO))
        general.sumar(kg, m3, cap_kg, cap_m3)
        por_zona[zona_id].sumar(kg, m3, cap_kg, cap_m3)
    salida = [
        OcupacionZona(
            zona=ZonaRef.model_validate(zonas[z], from_attributes=True),
            **acum.ocupacion().model_dump(),
        )
        for z, acum in por_zona.items()
    ]
    return general.ocupacion(), salida


def alertas_stock_minimo(db: Session) -> list[AlertaOut]:
    """Productos activos con Σ inventario < stock_minimo (RN-06), mayor faltante primero."""
    stock = func.coalesce(func.sum(Inventario.cantidad), 0)
    filas = db.execute(
        select(Producto, stock.label("stock_total"))
        .outerjoin(Inventario, Inventario.producto_id == Producto.id)
        .where(Producto.activo.is_(True))
        .group_by(Producto.id)
        .having(stock < Producto.stock_minimo)
    ).all()
    alertas = [
        AlertaOut(
            producto=ProductoRef.model_validate(p),
            stock_total=total,
            stock_minimo=p.stock_minimo,
            faltante=p.stock_minimo - total,
        )
        for p, total in filas
    ]
    return sorted(alertas, key=lambda a: (-a.faltante, a.producto.sku))


def inicio_del_dia(ahora: datetime, zona: str) -> datetime:
    """00:00 locales del día de `ahora` en la zona del almacén, expresado en UTC."""
    local = ahora.astimezone(ZoneInfo(zona))
    return local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def _movimientos_hoy(db: Session, ahora: datetime) -> int:
    inicio = inicio_del_dia(ahora, get_settings().zona_horaria)
    return (
        db.scalar(select(func.count()).select_from(Movimiento).where(Movimiento.fecha >= inicio))
        or 0
    )


def dashboard(db: Session, ahora: datetime | None = None) -> DashboardOut:
    """`ahora` solo se inyecta en pruebas; por defecto es el instante actual (UTC)."""
    ahora = ahora or datetime.now(UTC)
    general, por_zona = ocupaciones(db)
    return DashboardOut(
        ocupacion_general=general,
        ocupacion_por_zona=por_zona,
        bajo_minimo=alertas_stock_minimo(db),
        movimientos_recientes=movimiento_service.recientes(db, RECIENTES),
        movimientos_hoy=_movimientos_hoy(db, ahora),
        generado_en=ahora,
    )
