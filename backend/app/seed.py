"""Datos demo: python -m app.seed [--volumen [ESCALA]].

Idempotente: cada fila se busca por su clave natural (username, código, SKU) y solo se crea si
falta; nunca se modifica ni se borra lo que ya existe (un usuario existente conserva su clave).
Los movimientos se crean por `movimiento_service.crear` (RN-01, RN-03, RN-05) con fecha repartida
en los últimos 30 días (parámetro interno `fecha`, no expuesto en la API) y se generan una sola
vez: la marca es el motivo "Seed demo: ..." (o "Seed volumen: ..." con --volumen).

Si una corrida se interrumpe, la siguiente retoma los movimientos que faltan (cada motivo lleva
su índice en el plan: "Seed demo #00012: ..."). Si la BD tiene zonas A/B/C o SKU demo que el seed
no creó, aborta sin escribir nada.

Al final publica el layout 3D inicial con el generador determinista (sin LLM; specs/almacen-3d.md,
sección 8): si ya hay uno publicado no hace nada.
"""

import argparse
import random
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.seguridad import hashear_password
from app.models.almacen import Almacen
from app.models.configuracion import Configuracion
from app.models.estante import Estante
from app.models.modelo3d import Modelo3D
from app.models.movimiento import Movimiento
from app.models.nivel import Nivel
from app.models.pasillo import Pasillo
from app.models.producto import Producto
from app.models.usuario import Usuario
from app.models.zona import Zona
from app.schemas.movimientos import EntradaCreate, SalidaCreate, TrasladoCreate
from app.seed_catalogo import PRODUCTOS, USUARIOS_DEMO, ZONAS
from app.seed_plan import OBJETIVOS, Evento, NivelSim, Plan, ProdSim
from app.seed_verificacion import ConflictoSeed, conflictos_productos, conflictos_zona
from app.services import consultas_ia, layout_service, movimiento_service
from app.services.layout_generador import generar_determinista
from app.services.layout_validacion import calcular_estructura_hash

SEMILLA = 20261215
PASILLOS_POR_ZONA = 2
ESTANTES_POR_PASILLO = 3
NIVELES_POR_ESTANTE = 3
MOVIMIENTOS_DEMO = 520
VOLUMEN = {"productos": 5000, "movimientos": 50_000, "niveles": 1980}
DIAS = 30
MARCA_DEMO = "Seed demo"
MARCA_VOLUMEN = "Seed volumen"
AVISO_VOLUMEN = (
    "--volumen es solo para una BD de rendimiento: sus niveles no caben en el almacén de "
    "40 x 25 m y no se podrá publicar un layout válido (RN-10) con ellos"
)


@dataclass
class Resumen:
    creados: dict[str, int] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)

    def sumar(self, clave: str, n: int = 1) -> None:
        if n:
            self.creados[clave] = self.creados.get(clave, 0) + n


# --- Usuarios, almacén y estructura ---


def asegurar_usuarios(db: Session, resumen: Resumen) -> dict[str, Usuario]:
    usuarios = {}
    for username, nombre, rol, password in USUARIOS_DEMO:
        usuario = db.scalar(select(Usuario).where(Usuario.username == username))
        if usuario is None:
            usuario = Usuario(
                username=username,
                nombre=nombre,
                rol=rol,
                password_hash=hashear_password(password),
            )
            db.add(usuario)
            resumen.sumar("usuarios")
        else:
            resumen.avisos.append(f"Usuario '{username}' ya existía: no se modificó")
        usuarios[username] = usuario
    db.commit()
    return usuarios


def asegurar_almacen(db: Session) -> None:
    """La migración 0002 ya crea estas filas; en bases sin migrar las crea el seed."""
    if db.get(Almacen, 1) is None:
        db.add(
            Almacen(
                id=1,
                nombre="Almacén central",
                largo_m=Decimal(40),
                ancho_m=Decimal(25),
                alto_m=Decimal(8),
                entrada_x=Decimal(0),
                entrada_z=Decimal(12),
            )
        )
    if db.get(Configuracion, 1) is None:
        db.add(Configuracion(id=1))
    db.commit()


def _obtener_o_crear[T](
    db: Session, modelo: type[T], filtro: dict[str, object], resto: dict
) -> tuple[T, bool]:
    fila = db.scalar(select(modelo).filter_by(**filtro))
    if fila is not None:
        return fila, False
    fila = modelo(**filtro, **resto)
    db.add(fila)
    db.flush()
    return fila, True


def _crear_zona(
    db: Session,
    resumen: Resumen,
    codigo: str,
    nombre: str,
    cap: tuple[int, str],
    estructura: tuple[int, int],
) -> None:
    zona, nueva = _obtener_o_crear(db, Zona, {"codigo": codigo}, {"nombre": nombre})
    resumen.sumar("zonas", nueva)
    for pi in range(estructura[0]):
        pasillo, nuevo = _obtener_o_crear(
            db, Pasillo, {"zona_id": zona.id, "codigo": f"P{pi + 1}"}, {"ancho_m": Decimal(3)}
        )
        resumen.sumar("pasillos", nuevo)
        for ei in range(estructura[1]):
            medidas = {"largo_m": Decimal("3.5"), "fondo_m": Decimal(1), "alto_m": Decimal(3)}
            estante, nuevo = _obtener_o_crear(
                db, Estante, {"pasillo_id": pasillo.id, "codigo": f"E{ei + 1}"}, medidas
            )
            resumen.sumar("estantes", nuevo)
            for numero in range(1, NIVELES_POR_ESTANTE + 1):
                datos = {
                    "alto_m": Decimal(1),
                    "capacidad_kg": Decimal(cap[0]),
                    "capacidad_m3": Decimal(cap[1]),
                }
                _, nuevo = _obtener_o_crear(
                    db, Nivel, {"estante_id": estante.id, "numero": numero}, datos
                )
                resumen.sumar("niveles", nuevo)


def asegurar_estructura(db: Session, resumen: Resumen) -> None:
    for codigo, nombre, cap_kg, cap_m3 in ZONAS:
        _crear_zona(
            db, resumen, codigo, nombre, (cap_kg, cap_m3), (PASILLOS_POR_ZONA, ESTANTES_POR_PASILLO)
        )
    db.commit()


def _dim_volumen(niveles: int) -> tuple[int, int]:
    """(pasillos por zona, estantes por pasillo) para ~`niveles` niveles en 3 zonas."""
    estantes = max(3, -(-niveles // NIVELES_POR_ESTANTE))
    pasillos = max(1, min(10, estantes // 22))
    return pasillos, max(1, -(-estantes // (3 * pasillos)))


def asegurar_estructura_volumen(db: Session, resumen: Resumen, niveles: int) -> None:
    """3 zonas V1..V3 con capacidad holgada; el número de estantes se ajusta a `niveles`."""
    pasillos, por_pasillo = _dim_volumen(niveles)
    for i in range(1, 4):
        _crear_zona(db, resumen, f"V{i}", f"Volumen {i}", (2000, "6.000"), (pasillos, por_pasillo))
    db.commit()


def niveles_de(db: Session, codigos_zona: Sequence[str]) -> list[tuple[Nivel, int]]:
    """Niveles de las zonas dadas, ordenados por zona/pasillo/estante/número, con índice de zona."""
    filas = db.execute(
        select(Nivel, Zona.codigo)
        .join(Estante, Estante.id == Nivel.estante_id)
        .join(Pasillo, Pasillo.id == Estante.pasillo_id)
        .join(Zona, Zona.id == Pasillo.zona_id)
        .where(Zona.codigo.in_(codigos_zona))
        .order_by(Zona.codigo, Pasillo.codigo, Estante.codigo, Nivel.numero)
    ).all()
    return [(nivel, list(codigos_zona).index(codigo)) for nivel, codigo in filas]


# --- Productos y movimientos ---


def _minimos(plan: Plan, rng: random.Random, bajos: int) -> list[Decimal]:
    """Stock mínimo por producto: ~25 % del stock final; `bajos` productos quedan por debajo."""
    con_stock = [i for i, total in enumerate(plan.totales) if total > 0]
    elegidos = set(rng.sample(con_stock, min(bajos, len(con_stock))))
    minimos = []
    for i, total in enumerate(plan.totales):
        if i in elegidos:
            valor = total * 1.6 + 3
        else:
            valor = max(1.0, total * 0.25) if total > 0 else 0.0
        minimos.append(Decimal(str(round(valor))))
    return minimos


def _crear_productos(
    db: Session, resumen: Resumen, filas: list[dict], minimos: list[Decimal] | None
) -> dict[str, Producto]:
    existentes = {
        p.sku: p
        for p in db.scalars(select(Producto).where(Producto.sku.in_([f["sku"] for f in filas])))
    }
    for i, fila in enumerate(filas):
        if fila["sku"] not in existentes:
            minimo = minimos[i] if minimos else Decimal(0)
            existentes[fila["sku"]] = Producto(**fila, stock_minimo=minimo)
            db.add(existentes[fila["sku"]])
            resumen.sumar("productos")
    db.commit()
    return existentes


def _filas_demo() -> list[dict]:
    return [
        {
            "sku": p.sku, "nombre": p.nombre, "categoria": p.categoria, "unidad_medida": p.unidad,
            "largo_m": p.dims[0], "ancho_m": p.dims[1], "alto_m": p.dims[2],
            "peso_kg": Decimal(p.peso), "permite_decimales": p.decimales,
        }
        for p in PRODUCTOS
    ]  # fmt: skip


def _filas_volumen(rng: random.Random, n: int) -> list[dict]:
    categorias = ("Repuestos", "Lubricantes", "Accesorios", "Retail", "Herramientas")
    filas = []
    for i in range(1, n + 1):
        lado = [Decimal(rng.randint(3, 40)) / 100 for _ in range(3)]
        filas.append(
            {
                "sku": f"VOL-{i:05d}", "nombre": f"Producto de volumen {i:05d}",
                "categoria": rng.choice(categorias), "unidad_medida": "unidad",
                "largo_m": lado[0], "ancho_m": lado[1], "alto_m": lado[2],
                "peso_kg": Decimal(rng.randint(5, 3000)) / 1000,
                "permite_decimales": i % 25 == 0,
            }
        )  # fmt: skip
    return filas


def _ejecutar_eventos(
    db: Session,
    plan: Plan,
    ids: dict[str, list[int]],
    usuarios: dict[str, Usuario],
    marca: str,
    ahora: datetime,
    rng: random.Random,
) -> int:
    """Crea los movimientos por el servicio, con fechas crecientes en los últimos 30 días."""
    inicio, total = ahora - timedelta(days=DIAS - 0.5), len(plan.eventos)
    motivos = {"ENTRADA": "recepción", "SALIDA": "despacho", "TRASLADO": "reubicación"}
    hechos = _hechos(db, marca, total)
    ultima = db.scalar(
        select(func.max(Movimiento.fecha)).where(Movimiento.motivo.like(f"{marca} #%"))
    )
    creados = 0
    for k, ev in enumerate(plan.eventos):
        fecha = inicio + (ahora - inicio) * ((k + rng.random() * 0.9) / total)  # rng siempre avanza
        if k < hechos:
            continue
        if ultima is not None:  # al retomar, las fechas nuevas no retroceden
            fecha = max(fecha, ultima.replace(tzinfo=UTC) + timedelta(seconds=1))
        _crear(db, ev, ids, usuarios, f"{marca} #{k:05d}: {motivos[ev.tipo]}", fecha)
        creados += 1
    return creados


def _hechos(db: Session, marca: str, total: int) -> int:
    """Cuántos movimientos del plan ya existen. Deben ser el prefijo 0..n-1 (se crean en orden)."""
    antiguos = db.scalar(
        select(func.count()).select_from(Movimiento).where(Movimiento.motivo.like(f"{marca}: %"))
    )
    if antiguos == total:  # siembra completa hecha con el formato sin índice (versión previa)
        return total
    motivos = db.scalars(select(Movimiento.motivo).where(Movimiento.motivo.like(f"{marca} #%")))
    indices = sorted(int(m[len(marca) + 2 : len(marca) + 7]) for m in motivos)
    if indices != list(range(len(indices))) or len(indices) > total:
        raise ConflictoSeed(
            f"Los movimientos '{marca}' existentes no son un prefijo del plan del seed "
            f"({len(indices)} de {total}); no se puede retomar sin riesgo de duplicar"
        )
    return len(indices)


def _crear(
    db: Session,
    ev: Evento,
    ids: dict[str, list[int]],
    usuarios: dict[str, Usuario],
    motivo: str,
    fecha: datetime,
) -> None:
    base = {
        "producto_id": ids["productos"][ev.producto],
        "cantidad": Decimal(str(ev.cantidad)),
        "motivo": motivo,
    }
    origen = ids["niveles"][ev.origen] if ev.origen is not None else None
    destino = ids["niveles"][ev.destino] if ev.destino is not None else None
    if ev.tipo == "ENTRADA":
        datos = EntradaCreate(tipo="ENTRADA", destino_nivel_id=destino, **base)
    elif ev.tipo == "SALIDA":
        datos = SalidaCreate(tipo="SALIDA", origen_nivel_id=origen, **base)
    else:
        datos = TrasladoCreate(
            tipo="TRASLADO", origen_nivel_id=origen, destino_nivel_id=destino, **base
        )
    autor = usuarios["supervisor" if ev.tipo == "TRASLADO" else "operario"]
    movimiento_service.crear(db, datos, autor, fecha=fecha)


def _sembrar_dataset(
    db: Session,
    resumen: Resumen,
    usuarios: dict[str, Usuario],
    *,
    marca: str,
    niveles: list[tuple[Nivel, int]],
    filas: list[dict],
    zonas_producto: list[int],
    movimientos: int,
    bajos: int,
    ahora: datetime,
    semilla: int,
) -> None:
    rng = random.Random(semilla)
    prods = [
        ProdSim(
            float(f["peso_kg"]),
            float(f["largo_m"] * f["ancho_m"] * f["alto_m"]),
            z,
            f["permite_decimales"],
        )
        for f, z in zip(filas, zonas_producto, strict=True)
    ]
    sims = [
        NivelSim(float(n.capacidad_kg), float(n.capacidad_m3), zona, OBJETIVOS[i % len(OBJETIVOS)])
        for i, (n, zona) in enumerate(niveles)
    ]
    plan = Plan(rng, prods, sims)
    plan.generar(movimientos)
    productos = _crear_productos(db, resumen, filas, _minimos(plan, rng, bajos))
    ids = {
        "productos": [productos[f["sku"]].id for f in filas],
        "niveles": [n.id for n, _ in niveles],
    }
    nuevos = _ejecutar_eventos(db, plan, ids, usuarios, marca, ahora, rng)
    resumen.sumar("movimientos", nuevos)
    if nuevos and nuevos < len(plan.eventos):
        resumen.avisos.append(f"Se retomó una siembra '{marca}' interrumpida: {nuevos} nuevos")


@dataclass
class _DatosVolumen:
    escala: float
    niveles: int
    filas: list[dict]
    zonas_producto: list[int]
    movimientos: int


def _preparar_volumen(escala: float) -> _DatosVolumen:
    n_productos = max(10, round(VOLUMEN["productos"] * escala))
    rng = random.Random(SEMILLA + 1)
    filas = _filas_volumen(rng, n_productos)
    return _DatosVolumen(
        escala,
        max(9, round(VOLUMEN["niveles"] * escala)),
        filas,
        [rng.randrange(3) for _ in filas],
        max(30, round(VOLUMEN["movimientos"] * escala)),
    )


def verificar_conflictos(db: Session, volumen: _DatosVolumen | None) -> None:
    """Aborta (sin escribir nada) si hay zonas o SKU previos que el seed no creó."""
    problemas = []
    estructura = (PASILLOS_POR_ZONA, ESTANTES_POR_PASILLO, NIVELES_POR_ESTANTE)
    for codigo, nombre, cap_kg, cap_m3 in ZONAS:
        problemas += conflictos_zona(db, codigo, nombre, (cap_kg, cap_m3), estructura, MARCA_DEMO)
    problemas += conflictos_productos(db, _filas_demo())
    if volumen:
        pasillos, por_pasillo = _dim_volumen(volumen.niveles)
        for i in range(1, 4):
            problemas += conflictos_zona(
                db, f"V{i}", f"Volumen {i}", (2000, "6.000"),
                (pasillos, por_pasillo, NIVELES_POR_ESTANTE), MARCA_VOLUMEN,
            )  # fmt: skip
        problemas += conflictos_productos(db, volumen.filas)
    if problemas:
        detalle = "\n  - ".join(problemas)
        raise ConflictoSeed(
            f"El seed no escribió nada porque hay datos previos que no creó:\n  - {detalle}"
        )


# --- Layout 3D inicial (cierra el pendiente de #45) ---


def _admin_publicador(db: Session) -> Usuario | None:
    """El usuario demo `admin` si es admin activo; si no, el primer admin activo por id."""
    demo = db.scalar(select(Usuario).where(Usuario.username == "admin"))
    if demo is not None and demo.rol == "admin" and demo.activo:
        return demo
    return db.scalar(
        select(Usuario).where(Usuario.rol == "admin", Usuario.activo.is_(True)).order_by(Usuario.id)
    )


def asegurar_layout(db: Session, resumen: Resumen) -> None:
    """Publica el layout demo con las mismas funciones de la API. Idempotente."""
    publicado = db.scalar(select(Modelo3D).where(Modelo3D.estado == "publicado"))
    if publicado is not None:
        estructura = consultas_ia.estructura_almacen(db)
        if calcular_estructura_hash(estructura) != publicado.estructura_hash:
            resumen.avisos.append(
                "El layout publicado está desactualizado respecto a la estructura"
            )
        return
    if db.scalar(select(Modelo3D).where(Modelo3D.estado == "borrador")) is not None:
        resumen.avisos.append(
            "Hay un borrador de layout sin publicar; el seed no publicó el layout demo"
        )
        return
    admin = _admin_publicador(db)
    if admin is None:
        resumen.avisos.append("No hay un administrador activo; el seed no publicó el layout demo")
        return
    estructura = consultas_ia.estructura_almacen(db)
    borrador = layout_service.crear_borrador(
        db, admin, generar_determinista(estructura), origen="determinista", estructura=estructura
    )
    if not borrador.valido:
        db.delete(borrador)
        db.commit()
        resumen.avisos.append("El layout generado no es válido (RN-10); el seed no lo publicó")
        return
    layout_service.publicar(db, admin)
    resumen.sumar("layouts")


def ejecutar(
    db: Session, *, volumen: float | None = None, ahora: datetime | None = None
) -> Resumen:
    """Siembra el demo (siempre) y, con `volumen` (escala 1.0 = architecture.md), el volumen."""
    ahora = ahora or datetime.now(UTC)
    datos_volumen = _preparar_volumen(volumen) if volumen else None
    verificar_conflictos(db, datos_volumen)
    resumen = Resumen()
    usuarios = asegurar_usuarios(db, resumen)
    asegurar_almacen(db)
    asegurar_estructura(db, resumen)
    _sembrar_dataset(
        db, resumen, usuarios, marca=MARCA_DEMO, niveles=niveles_de(db, [z[0] for z in ZONAS]),
        filas=_filas_demo(), zonas_producto=[p.zona for p in PRODUCTOS],
        movimientos=MOVIMIENTOS_DEMO, bajos=8, ahora=ahora, semilla=SEMILLA,
    )  # fmt: skip
    if datos_volumen:
        resumen.avisos.append(AVISO_VOLUMEN)
        asegurar_estructura_volumen(db, resumen, datos_volumen.niveles)
        _sembrar_dataset(
            db, resumen, usuarios, marca=MARCA_VOLUMEN,
            niveles=niveles_de(db, ["V1", "V2", "V3"]), filas=datos_volumen.filas,
            zonas_producto=datos_volumen.zonas_producto, movimientos=datos_volumen.movimientos,
            bajos=max(5, len(datos_volumen.filas) // 100), ahora=ahora, semilla=SEMILLA + 2,
        )  # fmt: skip
    asegurar_layout(db, resumen)
    return resumen


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Siembra datos demo del WMS (idempotente)")
    p.add_argument(
        "--volumen", nargs="?", type=float, const=1.0, metavar="ESCALA",
        help="añade datos de rendimiento: 5000 productos, 50 000 movimientos y ~2000 niveles "
        "(ESCALA multiplica esas cifras; 1 por defecto)",
    )  # fmt: skip
    args = p.parse_args(argv)
    with SessionLocal() as db:
        try:
            resumen = ejecutar(db, volumen=args.volumen)
        except ConflictoSeed as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 2
    for aviso in resumen.avisos:
        print(f"AVISO: {aviso}", file=sys.stderr)
    print("Creado:", resumen.creados or "nada nuevo (ya estaba sembrado)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
