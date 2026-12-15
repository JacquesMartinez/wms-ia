"""Exportación de los reportes a CSV, Excel y PDF a partir de los mismos datos del JSON."""

import csv
import io
from datetime import datetime
from decimal import Decimal
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import get_settings
from app.schemas.reportes import FilaDisponibilidad, ReporteDisponibilidad, ReporteReposicion

Reporte = ReporteDisponibilidad | ReporteReposicion
TIPOS = {
    "csv": ("text/csv; charset=utf-8", "csv"),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    "pdf": ("application/pdf", "pdf"),
}
ENCAB_DISP = ["SKU", "Nombre", "Categoría", "Unidad", "Ubicaciones", "Total"]
ENCAB_REP = ["SKU", "Nombre", "Stock total", "Stock mínimo", "Cantidad sugerida"]
TITULOS = {"disponibilidad": "Reporte de disponibilidad", "reposicion": "Reporte de reposición"}


def hora_local(fecha: datetime) -> datetime:
    return fecha.astimezone(ZoneInfo(get_settings().zona_horaria))


def nombre_archivo(nombre: str, fecha: datetime, ext: str) -> str:
    return f"{nombre}_{hora_local(fecha):%Y%m%d}.{ext}"


def _num(valor: Decimal) -> str:
    texto = format(valor, "f")
    return texto.rstrip("0").rstrip(".") if "." in texto else texto


def _ubic(fila: FilaDisponibilidad) -> str:
    return "; ".join(f"{u.ruta}: {_num(u.cantidad)}" for u in fila.ubicaciones)


def _tabla(rep: Reporte) -> tuple[list[str], list[list[object]]]:
    """Encabezados y filas con valores numéricos reales (Decimal)."""
    if isinstance(rep, ReporteDisponibilidad):
        return ENCAB_DISP, [
            [f.sku, f.nombre, f.categoria, f.unidad_medida, _ubic(f), f.total] for f in rep.filas
        ]
    return ENCAB_REP, [
        [f.sku, f.nombre, f.stock_total, f.stock_minimo, f.cantidad_sugerida] for f in rep.filas
    ]


def _texto(v: object) -> str:
    return _num(v) if isinstance(v, Decimal) else str(v)


PELIGROSOS = ("=", "+", "-", "@", chr(9), chr(13))


def proteger(valor: object) -> object:
    """Anti inyección de fórmulas (CSV/Excel): el texto que empieza con = + - @ TAB CR lleva `'`.

    Los números (Decimal, int, float) pasan intactos.
    """
    if isinstance(valor, str) and valor.startswith(PELIGROSOS):
        return "'" + valor
    return valor


def a_csv(nombre: str, rep: Reporte) -> bytes:
    encabezados, filas = _tabla(rep)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(encabezados)
    for f in filas:
        w.writerow([_texto(proteger(v)) for v in f])
    return buf.getvalue().encode("utf-8-sig")  # BOM para que Excel muestre los acentos


def a_xlsx(nombre: str, rep: Reporte) -> bytes:
    encabezados, filas = _tabla(rep)
    wb = Workbook()
    ws = wb.active
    ws.title = nombre.capitalize()
    ws.append(encabezados)
    for celda in ws[1]:
        celda.font = Font(bold=True)
    for f in filas:
        ws.append([float(v) if isinstance(v, Decimal) else proteger(v) for v in f])
    if not filas and isinstance(rep, ReporteReposicion) and rep.mensaje:
        ws.append([rep.mensaje])
    for i, titulo in enumerate(encabezados, start=1):
        ancho = max([len(titulo)] + [len(_texto(f[i - 1])) for f in filas[:500]])
        ws.column_dimensions[get_column_letter(i)].width = min(max(ancho + 2, 10), 70)
    for fila in ws.iter_rows(min_row=2):
        for celda in fila:
            if isinstance(celda.value, str):
                celda.data_type = "s"  # nunca fórmula, aunque el texto empiece con "="
                celda.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def a_pdf(nombre: str, rep: Reporte) -> bytes:
    encabezados, filas = _tabla(rep)
    estilos = getSampleStyleSheet()
    chico = estilos["BodyText"].clone("celda", fontSize=7.5, leading=9)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), title=TITULOS[nombre])
    local = hora_local(rep.generado_en)
    historia: list = [
        Paragraph(TITULOS[nombre], estilos["Title"]),
        Paragraph(f"Generado el {local:%d/%m/%Y %H:%M} ({local.tzname()})", estilos["Normal"]),
        Spacer(1, 10),
    ]
    if isinstance(rep, ReporteReposicion):
        historia.insert(
            2, Paragraph(f"Factor de reposición: {_num(rep.factor)}", estilos["Normal"])
        )
    if not filas and isinstance(rep, ReporteReposicion) and rep.mensaje:
        historia.append(Paragraph(escape(rep.mensaje), estilos["Normal"]))
    else:
        datos = [encabezados] + [[Paragraph(escape(_texto(v)), chico) for v in f] for f in filas]
        t = Table(datos, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        historia.append(t)
    doc.build(historia)
    return buf.getvalue()


EXPORTADORES = {"csv": a_csv, "xlsx": a_xlsx, "pdf": a_pdf}
