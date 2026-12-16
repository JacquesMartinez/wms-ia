"""LLM simulado y determinista para pruebas y CI (LLM_PROVIDER=mock): sin red ni keys.

Imita la API de `openai` (`chat.completions.create`). Decide la herramienta por palabras clave de la
pregunta y redacta la respuesta SOLO con los datos que devolvieron las herramientas: no inventa
cantidades ni ubicaciones (AC-38, AC-39).
"""

import json
import re
import unicodedata
from types import SimpleNamespace
from typing import Any

MSG_NO_ENCONTRE = "No encontré ese producto en el inventario."
MSG_SIN_ACCIONES = (
    "No puedo ejecutar acciones ni modificar datos desde el chat. "
    "Para registrar un movimiento use la pantalla Registrar movimiento."
)
MSG_SIN_PRODUCTO = "No identifiqué el producto. Indique su nombre o SKU."

_ACCION = re.compile(
    r"^\W*(por favor\W+)?(quiero\s+|puedes\s+|necesito\s+)?"
    r"(elimin|borr|registr|cre[ae]|modific|actualiz|cambi|muev|mover|traslad|agreg|anul|quit|"
    r"sac[ae]|ingres|da de baja|dar de baja)"
)
_VACIAS = {
    "cuantos", "cuantas", "cuanto", "cuanta", "quedan", "queda", "hay", "y", "en", "donde",
    "que", "estante", "estantes", "esta", "estan", "stock", "existencias", "el", "la", "los",
    "las", "un", "una", "unos", "unas", "tenemos", "tengo", "ubicacion", "ubicaciones",
    "almacen", "inventario", "producto", "productos", "me", "dime", "dame", "por", "favor",
    "se", "encuentra", "encuentran", "nivel", "pasillo", "zona", "al", "ahora", "actualmente",
}  # fmt: skip


def _sin_acentos(texto: str) -> str:
    base = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


def _singular(palabra: str) -> str:
    return palabra[:-1] if len(palabra) > 3 and palabra.endswith("s") else palabra


def extraer_producto(pregunta: str) -> str:
    """Nombre o SKU del producto mencionado ('¿cuántos filtros de aceite quedan?' -> 'filtro de aceite')."""
    sku = re.search(r"\b[A-Za-z]{2,}-?\d{2,}\b", pregunta)
    if sku:
        return sku.group(0).upper()
    palabras = [_sin_acentos(p) for p in re.findall(r"[\wñÑ]+", pregunta)]
    utiles = [p for p in palabras if p not in _VACIAS]
    while utiles and utiles[0] in {"de", "del"}:
        utiles.pop(0)
    while utiles and utiles[-1] in {"de", "del"}:
        utiles.pop()
    return " ".join(_singular(p) for p in utiles)


def _llamada(nombre: str, argumentos: dict[str, Any], numero: int) -> SimpleNamespace:
    funcion = SimpleNamespace(name=nombre, arguments=json.dumps(argumentos, ensure_ascii=False))
    return SimpleNamespace(id=f"mock-{numero}", type="function", function=funcion)


def _respuesta(contenido: str | None, llamadas: list[SimpleNamespace] | None = None) -> Any:
    mensaje = SimpleNamespace(content=contenido, tool_calls=llamadas or None)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=mensaje)],
        usage=SimpleNamespace(prompt_tokens=None, completion_tokens=None),
    )


def _num(valor: Any) -> str:
    texto = f"{valor:f}" if not isinstance(valor, str) else valor
    return texto.rstrip("0").rstrip(".") if "." in texto else texto


def _intencion(pregunta: str) -> tuple[str, dict[str, Any]] | None:
    """Herramienta inicial según la pregunta; None si no hay nada que consultar."""
    p = _sin_acentos(pregunta)
    if re.search(r"reponer|reposicion|bajo (el )?minimo|stock minimo|faltan", p):
        return "productos_bajo_minimo", {}
    if re.search(r"zona|ocupacion|llena|lleno", p) and not re.search(r"quedan|cuantos", p):
        return "ocupacion_almacen", {}
    if "movimiento" in p:
        return "movimientos_recientes", {}
    texto = extraer_producto(pregunta)
    return ("buscar_productos", {"texto": texto, "limite": 5}) if texto else None


def _datos(contenido: str) -> Any:
    try:
        return json.loads(contenido)
    except json.JSONDecodeError:
        return None


def _redactar(herramienta: str, datos: Any) -> str:
    if herramienta == "stock_producto":
        return _redactar_stock(datos)
    if herramienta == "productos_bajo_minimo":
        productos = (datos or {}).get("productos", [])
        if not productos:
            return "No hay productos por debajo del stock mínimo."
        filas = [
            f"{p['nombre']} ({p['sku']}): stock {_num(p['stock_total'])}, "
            f"mínimo {_num(p['stock_minimo'])}, reponer {_num(p['cantidad_sugerida'])}"
            for p in productos
        ]
        return "Productos por reponer: " + "; ".join(filas) + "."
    if herramienta == "ocupacion_almacen":
        zonas = (datos or {}).get("zonas", [])
        if not zonas:
            return "No hay zonas con información de ocupación."
        z = zonas[0]
        general = datos["general"]["pct"]
        return (
            f"La zona más llena es {z['codigo']} ({z['nombre']}) con {_num(z['pct'])} % de "
            f"ocupación. La ocupación general es {_num(general)} %."
        )
    if herramienta == "movimientos_recientes":
        if not datos:
            return "No encontré movimientos en ese período."
        filas = [f"#{m['id']} {m['tipo']} {_num(m['cantidad'])} de {m['sku']}" for m in datos]
        return "Movimientos recientes: " + "; ".join(filas) + "."
    return MSG_NO_ENCONTRE


def _redactar_stock(datos: Any) -> str:
    if not datos or datos.get("encontrado") is False:
        return MSG_NO_ENCONTRE
    producto = datos["producto"]
    nombre = f"{producto['nombre']} ({producto['sku']})"
    if not datos["ubicaciones"]:
        return f"{nombre} no tiene stock en el almacén."
    donde = "; ".join(f"{u['ruta']}: {_num(u['cantidad'])}" for u in datos["ubicaciones"])
    return f"Quedan {_num(datos['total'])} de {nombre}. Ubicaciones: {donde}."


def _ultima_llamada(mensajes: list[dict[str, Any]]) -> tuple[str, str]:
    """(herramienta, contenido) del último resultado de herramienta."""
    resultado = mensajes[-1]
    for m in reversed(mensajes):
        for c in m.get("tool_calls") or []:
            if c["id"] == resultado.get("tool_call_id"):
                return c["function"]["name"], resultado["content"]
    return "", resultado["content"]


def _elegir_ubicaciones(mensajes: list[dict[str, Any]]) -> Any:
    """Sugerencia de ubicación: elige los 3 primeros candidatos recibidos (ya vienen rankeados)."""
    contexto = json.loads(mensajes[-1]["content"])
    elegidas = [
        {
            "nivel_id": c["nivel_id"],
            "justificacion": f"Rotación {contexto['clase_rotacion']}; {c['ruta']}; "
            f"queda al {c['ocupacion_resultante_pct']:.0f} %",
        }
        for c in contexto["candidatos"][:3]
    ]
    return _respuesta(json.dumps({"propuestas": elegidas}, ensure_ascii=False))


def _proponer_layout(mensajes: list[dict[str, Any]]) -> Any:
    """Layout 3D: responde con las posiciones del generador determinista (solo posiciones)."""
    from app.services.layout_generador import generar_determinista

    crudo = re.search(r"<estructura>(.*)</estructura>", str(mensajes[1]["content"]), re.DOTALL)
    layout = generar_determinista(json.loads(crudo.group(1) if crudo else "{}"))
    posiciones = {
        "zonas": [
            {"id": z.id, "x": z.x, "z": z.z, "largo": z.largo, "ancho": z.ancho}
            for z in layout.zonas
        ],
        "pasillos": [
            {"id": p.id, "x1": p.x1, "z1": p.z1, "x2": p.x2, "z2": p.z2} for p in layout.pasillos
        ],
        "estantes": [
            {"id": e.id, "x": e.x, "z": e.z, "rotacion": e.rotacion} for e in layout.estantes
        ],
    }
    return _respuesta(json.dumps(posiciones))


def decidir(mensajes: list[dict[str, Any]]) -> Any:
    ultimo = mensajes[-1]
    if "TAREA: layout" in str(mensajes[0].get("content", "")):
        return _proponer_layout(mensajes)
    if str(mensajes[0].get("content", "")).startswith("Eres el asistente de ubicación"):
        return _elegir_ubicaciones(mensajes)
    if ultimo["role"] == "tool":
        herramienta, contenido = _ultima_llamada(mensajes)
        datos = _datos(contenido)
        if herramienta == "buscar_productos":
            if not datos:
                return _respuesta(MSG_NO_ENCONTRE)
            llamada = _llamada("stock_producto", {"producto_id": datos[0]["id"]}, len(mensajes))
            return _respuesta(None, [llamada])
        return _respuesta(_redactar(herramienta, datos))
    pregunta = str(ultimo["content"])
    if _ACCION.search(_sin_acentos(pregunta)):
        return _respuesta(MSG_SIN_ACCIONES)
    intencion = _intencion(pregunta)
    if intencion is None:
        return _respuesta(MSG_SIN_PRODUCTO)
    return _respuesta(None, [_llamada(intencion[0], intencion[1], len(mensajes))])


class _Completions:
    def create(self, *, messages: list[dict[str, Any]], **_: Any) -> Any:
        return decidir(messages)


class ClienteMock:
    """Sustituto de `OpenAI(...)` en pruebas."""

    def __init__(self) -> None:
        self.chat = SimpleNamespace(completions=_Completions())
