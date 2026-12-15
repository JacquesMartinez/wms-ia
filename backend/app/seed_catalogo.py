"""Catálogo fijo de datos demo (usuarios, zonas y 60 productos). Solo datos, sin lógica."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class ProductoDemo:
    sku: str
    nombre: str
    categoria: str
    unidad: str
    largo: str
    ancho: str
    alto: str
    peso: str
    decimales: bool
    zona: int  # índice en ZONAS

    @property
    def dims(self) -> tuple[Decimal, Decimal, Decimal]:
        return Decimal(self.largo), Decimal(self.ancho), Decimal(self.alto)


# Contraseñas DEMO públicas (documentadas en README y specs); no son secretos reales.
USUARIOS_DEMO = (
    ("admin", "Administrador Demo", "admin", "Admin-demo-2026"),
    ("supervisor", "Supervisor Demo", "supervisor", "Supervisor-demo-2026"),
    ("operario", "Operario Demo", "operario", "Operario-demo-2026"),
    ("consulta", "Consulta Demo", "consulta", "Consulta-demo-2026"),
)

# (código, nombre, capacidad_kg por nivel, capacidad_m3 por nivel)
ZONAS = (
    ("A", "Autopartes y repuestos", 1200, "3.000"),
    ("B", "Lubricantes, neumáticos y accesorios", 900, "3.000"),
    ("C", "Retail y herramientas", 600, "3.000"),
)

_P = ProductoDemo
# fmt: off
PRODUCTOS = (
    # Zona A: autopartes
    _P("AUT-001", "Filtro de aceite universal", "Filtros", "unidad", "0.10", "0.10", "0.12", "0.4", False, 0),
    _P("AUT-002", "Filtro de aire motor 1.6", "Filtros", "unidad", "0.28", "0.20", "0.05", "0.35", False, 0),
    _P("AUT-003", "Filtro de combustible", "Filtros", "unidad", "0.15", "0.08", "0.08", "0.3", False, 0),
    _P("AUT-004", "Pastillas de freno delanteras", "Frenos", "juego", "0.16", "0.10", "0.06", "1.2", False, 0),
    _P("AUT-005", "Pastillas de freno traseras", "Frenos", "juego", "0.14", "0.09", "0.05", "0.9", False, 0),
    _P("AUT-006", "Disco de freno ventilado", "Frenos", "unidad", "0.30", "0.30", "0.06", "6.5", False, 0),
    _P("AUT-007", "Bomba de agua", "Motor", "unidad", "0.18", "0.16", "0.14", "1.8", False, 0),
    _P("AUT-008", "Correa de distribución", "Motor", "unidad", "0.25", "0.20", "0.04", "0.4", False, 0),
    _P("AUT-009", "Kit de embrague", "Transmisión", "kit", "0.30", "0.30", "0.12", "7.5", False, 0),
    _P("AUT-010", "Amortiguador delantero", "Suspensión", "unidad", "0.55", "0.12", "0.12", "3.2", False, 0),
    _P("AUT-011", "Amortiguador trasero", "Suspensión", "unidad", "0.50", "0.10", "0.10", "2.6", False, 0),
    _P("AUT-012", "Rótula de suspensión", "Suspensión", "unidad", "0.14", "0.08", "0.08", "0.7", False, 0),
    _P("AUT-013", "Batería 12V 60Ah", "Eléctrico", "unidad", "0.24", "0.17", "0.19", "14.5", False, 0),
    _P("AUT-014", "Alternador 90A", "Eléctrico", "unidad", "0.22", "0.18", "0.18", "5.8", False, 0),
    _P("AUT-015", "Motor de arranque", "Eléctrico", "unidad", "0.25", "0.15", "0.15", "4.9", False, 0),
    _P("AUT-016", "Bujía de iridio", "Encendido", "unidad", "0.08", "0.03", "0.03", "0.06", False, 0),
    _P("AUT-017", "Bobina de encendido", "Encendido", "unidad", "0.12", "0.05", "0.05", "0.25", False, 0),
    _P("AUT-018", "Sensor de oxígeno", "Eléctrico", "unidad", "0.10", "0.06", "0.06", "0.15", False, 0),
    _P("AUT-019", "Radiador de aluminio", "Refrigeración", "unidad", "0.65", "0.45", "0.04", "4.5", False, 0),
    _P("AUT-020", "Termostato con carcasa", "Refrigeración", "unidad", "0.10", "0.09", "0.07", "0.35", False, 0),
    _P("AUT-021", "Cable de bujías (juego)", "Encendido", "juego", "0.30", "0.15", "0.04", "0.5", False, 0),
    _P("AUT-022", "Manguera de radiador", "Refrigeración", "metro", "0.10", "0.10", "0.10", "0.4", True, 0),
    # Zona B: lubricantes, neumáticos y accesorios
    _P("LUB-001", "Aceite 5W-30 sintético 4 L", "Lubricantes", "bidón", "0.20", "0.12", "0.28", "3.6", False, 1),
    _P("LUB-002", "Aceite 10W-40 semisintético 4 L", "Lubricantes", "bidón", "0.20", "0.12", "0.28", "3.5", False, 1),
    _P("LUB-003", "Aceite 20W-50 mineral 1 L", "Lubricantes", "botella", "0.09", "0.07", "0.22", "0.9", False, 1),
    _P("LUB-004", "Aceite para transmisión 75W-90 1 L", "Lubricantes", "botella", "0.09", "0.07", "0.22", "0.95", False, 1),
    _P("LUB-005", "Líquido de frenos DOT4 500 ml", "Lubricantes", "botella", "0.07", "0.07", "0.18", "0.55", False, 1),
    _P("LUB-006", "Refrigerante concentrado (a granel)", "Lubricantes", "litro", "0.10", "0.10", "0.10", "1.05", True, 1),
    _P("LUB-007", "Grasa multipropósito (a granel)", "Lubricantes", "kg", "0.10", "0.10", "0.10", "1.0", True, 1),
    _P("NEU-001", "Neumático 185/65 R15", "Neumáticos", "unidad", "0.62", "0.62", "0.19", "8.5", False, 1),
    _P("NEU-002", "Neumático 205/55 R16", "Neumáticos", "unidad", "0.64", "0.64", "0.21", "9.8", False, 1),
    _P("NEU-003", "Neumático 225/45 R17", "Neumáticos", "unidad", "0.65", "0.65", "0.23", "10.6", False, 1),
    _P("NEU-004", "Neumático 265/65 R17 (camioneta)", "Neumáticos", "unidad", "0.78", "0.78", "0.27", "16.5", False, 1),
    _P("NEU-005", "Cámara de aire R15", "Neumáticos", "unidad", "0.35", "0.30", "0.06", "1.1", False, 1),
    _P("ACC-001", "Limpiaparabrisas 22 pulgadas", "Accesorios", "unidad", "0.58", "0.04", "0.03", "0.2", False, 1),
    _P("ACC-002", "Cubreasientos universales", "Accesorios", "juego", "0.50", "0.40", "0.15", "2.8", False, 1),
    _P("ACC-003", "Alfombras de goma (juego)", "Accesorios", "juego", "0.60", "0.45", "0.06", "3.0", False, 1),
    _P("ACC-004", "Cargador USB para auto", "Accesorios", "unidad", "0.10", "0.06", "0.04", "0.08", False, 1),
    _P("ACC-005", "Cables de arranque 3 m", "Accesorios", "unidad", "0.30", "0.20", "0.08", "1.5", False, 1),
    _P("ACC-006", "Kit de emergencia (triángulos, chaleco)", "Accesorios", "kit", "0.45", "0.30", "0.12", "2.2", False, 1),
    _P("ACC-007", "Shampoo para auto 1 L", "Limpieza", "botella", "0.09", "0.07", "0.25", "1.05", False, 1),
    _P("ACC-008", "Cera líquida 500 ml", "Limpieza", "botella", "0.07", "0.07", "0.20", "0.6", False, 1),
    # Zona C: retail y herramientas
    _P("HER-001", "Juego de llaves combinadas 12 pzas", "Herramientas", "juego", "0.40", "0.20", "0.06", "2.4", False, 2),
    _P("HER-002", "Juego de dados 1/2 pulgada 40 pzas", "Herramientas", "juego", "0.38", "0.27", "0.08", "4.2", False, 2),
    _P("HER-003", "Gato hidráulico 2 t", "Herramientas", "unidad", "0.50", "0.20", "0.20", "9.5", False, 2),
    _P("HER-004", "Llave de cruz", "Herramientas", "unidad", "0.45", "0.45", "0.03", "1.6", False, 2),
    _P("HER-005", "Compresor de aire portátil 12V", "Herramientas", "unidad", "0.28", "0.20", "0.14", "2.1", False, 2),
    _P("HER-006", "Multímetro digital", "Herramientas", "unidad", "0.18", "0.09", "0.05", "0.35", False, 2),
    _P("HER-007", "Taladro inalámbrico 18V", "Herramientas", "unidad", "0.30", "0.25", "0.09", "1.9", False, 2),
    _P("RET-001", "Linterna LED recargable", "Retail", "unidad", "0.20", "0.06", "0.06", "0.35", False, 2),
    _P("RET-002", "Cinta aislante 20 m", "Retail", "unidad", "0.08", "0.08", "0.02", "0.1", False, 2),
    _P("RET-003", "Cable eléctrico calibre 14 (a granel)", "Retail", "metro", "0.05", "0.05", "0.05", "0.05", True, 2),
    _P("RET-004", "Pintura en aerosol negro mate", "Retail", "unidad", "0.07", "0.07", "0.21", "0.45", False, 2),
    _P("RET-005", "Silicona selladora 300 ml", "Retail", "unidad", "0.06", "0.06", "0.24", "0.4", False, 2),
    _P("RET-006", "Guantes de trabajo (par)", "Retail", "par", "0.28", "0.14", "0.03", "0.18", False, 2),
    _P("RET-007", "Casco de seguridad", "Retail", "unidad", "0.30", "0.25", "0.20", "0.4", False, 2),
    _P("RET-008", "Extintor 1 kg para auto", "Retail", "unidad", "0.28", "0.10", "0.10", "1.8", False, 2),
    _P("RET-009", "Pila alcalina AA (caja de 24)", "Retail", "caja", "0.20", "0.12", "0.06", "0.65", False, 2),
    _P("RET-010", "Bombillo halógeno H4", "Retail", "unidad", "0.08", "0.06", "0.06", "0.06", False, 2),
    _P("RET-011", "Fusibles surtidos (caja)", "Retail", "caja", "0.12", "0.08", "0.04", "0.15", False, 2),
)
# fmt: on
