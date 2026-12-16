# Almacén virtual 3D (gemelo digital) generado por IA

La IA no dibuja el 3D: **propone un layout**, es decir, un JSON con la posición y las medidas de
cada zona, pasillo, estante y nivel. El backend valida ese JSON, el administrador lo aprueba y el
frontend lo dibuja siempre igual a partir de él. Así se cumple el indicador I7 "100 % de ubicaciones
en su posición correcta": el validador lo comprueba antes de publicar.

Fuentes que mandan sobre este documento (decisión del director, PR 11 y 12): `specs/api.md`
(sección "Almacén 3D"), `specs/business-rules.md` (RN-09, RN-10, RN-11, P-13..P-15, P-17, P-20..P-23),
`specs/data-model.md` (`modelos_3d`) y `specs/acceptance-criteria.md` (AC-42..AC-55, AC-63..AC-69,
AC-71, AC-74..AC-76). La guía original del director se ajustó a ellas; las diferencias están en la
última sección.

Reparto por PR:

| PR | Alcance |
|---|---|
| 13 (este, #35, #36, #38, #41, cierra el pendiente de #45) | Backend: modelo `modelos_3d` + migración, `app/schemas/layout.py`, `validar_layout()`, `estructura_hash`, propuesta (LLM + reintento + generador determinista), borrador (ver, editar, descartar), publicar, versiones, sincronización, `GET /almacen/layout` (aceptado por el director en este PR, C-02) y publicación del layout inicial en el seed |
| 14 | Visor 3D (`frontend/src/almacen3d`, incluye `types.ts`), `GET /almacen/estado`, bus SSE de `GET /almacen/eventos` |
| 15 | `ruta_service` (A*), `GET /almacen/ruta`, `GET /almacen/buscar` y `distancia_entrada_m` en la herramienta MCP `niveles_disponibles` |

## 1. Ciclo de vida del modelo 3D

1. El admin registra o cambia la estructura (jerarquía, medidas y entrada; P-13) y pide una
   propuesta: `POST /api/v1/almacen/layout/propuesta`.
2. `layout_service.proponer()` lee la estructura con la misma función de solo lectura que la
   herramienta MCP `estructura_almacen` y le pide al LLM (OpenRouter, `temperature = 0`, respuesta
   JSON) las posiciones.
3. `validar_layout()` aplica RN-10. Si hay errores, se reintenta **una vez** con la lista de errores.
   Si vuelve a fallar (o el LLM no responde), se usa el **generador determinista en grilla**.
4. Se guarda como **borrador** en `modelos_3d` (`origen` = `ia` o `determinista`) con `valido`,
   `errores`, `advertencias` y `estructura_hash`.
5. El admin revisa el borrador junto al publicado, puede editarlo (`PUT /almacen/layout/borrador`,
   `origen = manual`) y elige **Publicar** (`POST /almacen/layout/borrador/publicar`) o **Descartar**
   (`DELETE /almacen/layout/borrador`) (RN-09). Al publicar, el anterior pasa a `archivado`.
6. Todos los usuarios ven siempre la versión publicada (`GET /almacen/layout`). Si no hay ninguna,
   la respuesta es 200 con `publicado: false` y un aviso (ADR-15).

## 2. Endpoints (copia de api.md; api.md manda)

| Método y ruta (`/api/v1`) | Rol | Qué hace | Issue | PR |
|---|---|---|---|---|
| `GET /almacen/layout` | A S O C | Siempre 200 `{publicado, layout: LayoutOut \| null, mensaje}` | #29, #37 | 13 |
| `POST /almacen/layout/propuesta` | A | Crea el borrador (IA o determinista). 201; 409 si ya hay borrador | #35 | 13 |
| `GET /almacen/layout/borrador` | A | Borrador con su validación. 404 si no hay | #36 | 13 |
| `PUT /almacen/layout/borrador` | A | Edición manual del borrador (`origen = manual`), revalidado | #36 | 13 |
| `POST /almacen/layout/borrador/publicar` | A | Publica el borrador y archiva el anterior. 422 si tiene errores | #36 | 13 |
| `DELETE /almacen/layout/borrador` | A | Descarta el borrador. 204 | #36 | 13 |
| `GET /almacen/layout/sincronizacion` | A | ¿El publicado coincide con la estructura actual? | #38 | 13 |
| `GET /almacen/layout/versiones` | A | `Pagina[LayoutResumen]`, `version DESC` | #41 | 13 |
| `GET /almacen/layout/{id}` | A | Una versión en solo lectura (se declara después de las rutas literales) | #41 | 13 |
| `GET /almacen/estado` | A S O C | Ocupación y color por nivel + `layout_version` | #31 | 14 |
| `GET /almacen/eventos` | A S O C | SSE (`inventario`, `alerta_stock`, `layout`; ping 25 s) | #34 | 14 |
| `GET /ubicaciones/niveles/{id}` | A S O C | Detalle del nivel (ya implementado) | #33 | — |
| `GET /almacen/buscar?q=` | A S O C | Niveles donde está el producto | #30 | 15 |
| `GET /almacen/ruta?nivel_id=&desde_nivel_id=` | A S O C | Ruta más corta (200 con `encontrada` y `motivo`) | #30 | 15 |

Códigos y mensajes exactos de cada endpoint: api.md. Mensajes de RN-09 (business-rules.md):
409 `"Ya existe un borrador de layout; publíquelo o descártelo antes de crear otro"`,
404 `"No hay un borrador de layout"`, 404 `"Versión de layout {id} no encontrada"`. El 403 de
`POST /almacen/layout/borrador/publicar` es `"Solo un administrador puede publicar el layout"`
(RN-09, C-02: la dependencia del endpoint lo devuelve en lugar del genérico); el resto de los
endpoints de admin usan el genérico `"No tiene permisos para realizar esta acción"`.

## 3. Esquema del layout JSON

### 3.1 Sistema de coordenadas y unidades

- **Unidades**: metros en todo (posiciones, medidas y alturas). Números JSON; en el backend `float`
  redondeado a 3 decimales (milímetros) al normalizar. Las medidas de origen (BD) son `Decimal`.
- **Origen**: `(x, y, z) = (0, 0, 0)` en una esquina del almacén, sobre el piso. El almacén ocupa
  `x ∈ [0, largo]`, `z ∈ [0, ancho]`, `y ∈ [0, alto]` (`almacen.largo_m`, `ancho_m`, `alto_m`).
  `y` es la altura (y hacia arriba, igual que three.js); la planta es el plano `x–z`.
- **Entrada**: un punto `(x, z)` de la planta (`almacen.entrada_x`, `entrada_z`); debe estar en el
  borde (si no, advertencia `ENTRADA_FUERA_DE_PERIMETRO`). En el seed, `(0, 12)`, en la pared `x = 0`.
- **Zona**: rectángulo de planta con **esquina mínima** `(x, z)`, `largo` sobre x y `ancho` sobre z.
  Es solo una referencia visual (piso coloreado y etiqueta).
- **Pasillo**: **segmento central** `(x1, z1) → (x2, z2)` alineado a un eje (`x1 = x2` o `z1 = z2`,
  largo > 0) con `ancho` total. Su rectángulo es el segmento ensanchado `ancho / 2` a cada lado, sin
  prolongarse en las puntas. Ej.: `x1=2, z1=11, x2=14.5, z2=11, ancho=3` →
  `x ∈ [2, 14.5]`, `z ∈ [9.5, 12.5]`.
- **Estante**: `(x, z)` es el **centro** de su caja en planta (como un `mesh` de three.js). Medidas
  `largo` y `fondo`. `rotacion` en grados sobre el eje y, **solo `0`, `90`, `180` o `270`**
  (en el frontend `rotation.y = rotacion · π / 180`).
  - Huella (AABB) en planta: con `0` o `180`, `dx = largo`, `dz = fondo`; con `90` o `270`,
    `dx = fondo`, `dz = largo`. Caja: `x ∈ [x − dx/2, x + dx/2]`, `z ∈ [z − dz/2, z + dz/2]`.
  - Frente del estante (lado por el que se accede, lo usa la ruta del PR 15): `0` → +z,
    `90` → +x, `180` → −z, `270` → −x.
- **Nivel**: `y` = altura de la **base** del nivel sobre el piso, `alto` = su altura. Caja del nivel =
  huella del estante × `[y, y + alto]`. `numero` 1 = abajo. `y` se calcula siempre en el backend:
  `y(n) = Σ alto` de los niveles **activos** del mismo estante con número menor (el primero, 0).

### 3.2 Documento

```json
{
  "version": 1,
  "almacen": {"largo": 40, "ancho": 25, "alto": 8, "entrada": {"x": 0, "z": 12}},
  "zonas":    [{"id": 1, "codigo": "A", "x": 2, "z": 8.5, "largo": 12.5, "ancho": 8}],
  "pasillos": [{"id": 1, "zona_id": 1, "x1": 2, "z1": 11, "x2": 14.5, "z2": 11, "ancho": 3}],
  "estantes": [{"id": 1, "pasillo_id": 1, "x": 4.25, "z": 9, "largo": 3.5, "fondo": 1,
                "rotacion": 0,
                "niveles": [{"nivel_id": 1, "numero": 1, "y": 0, "alto": 1},
                            {"nivel_id": 2, "numero": 2, "y": 1, "alto": 1},
                            {"nivel_id": 3, "numero": 3, "y": 2, "alto": 1}]}]
}
```

Es exactamente el `Layout` de api.md (`{version, almacen: {largo, ancho, alto, entrada: {x, z}},
zonas: [{id, codigo, x, z, largo, ancho}], pasillos: [{id, zona_id, x1, z1, x2, z2, ancho}],
estantes: [{id, pasillo_id, x, z, largo, fondo, rotacion, niveles: [{nivel_id, numero, y, alto}]}]}`),
sin campos extra.

Procedencia de cada campo (P-13: el admin registra, la IA solo propone posiciones):

| Campo | Lo decide | Fuente |
|---|---|---|
| `version` | backend | `modelos_3d.version` |
| `almacen.*` | admin | tabla `almacen` |
| `zonas[].id`, `codigo` | admin | `zonas` |
| `zonas[].x`, `z`, `largo`, `ancho` | IA / generador / admin al editar | propuesta |
| `pasillos[].id`, `zona_id`, `ancho` | admin | `pasillos` (`ancho_m`) |
| `pasillos[].x1`, `z1`, `x2`, `z2` | IA / generador / admin al editar | propuesta |
| `estantes[].id`, `pasillo_id`, `largo`, `fondo` | admin | `estantes` (`largo_m`, `fondo_m`) |
| `estantes[].x`, `z`, `rotacion` | IA / generador / admin al editar | propuesta |
| `niveles[].nivel_id`, `numero`, `alto`, `y` | admin (`y` calculado) | `niveles` activos |

**Normalización** (`layout_service.normalizar(layout, estructura)`): antes de validar, al proponer,
al editar (PUT) y al publicar, el backend **reescribe** desde la BD los campos registrados de los
elementos cuyo id existe (`version`, `almacen`, `zonas[].codigo`, `pasillos[].zona_id` y `ancho`,
`estantes[].pasillo_id`, `largo`, `fondo`, `niveles[].numero`, `alto`, `y`) y redondea a 3
decimales. No agrega, no quita ni mueve elementos: los ids desconocidos, faltantes, duplicados o en
otro estante se informan como errores de `validar_layout()`. Así el admin solo puede cambiar
posiciones con el PUT y las medidas siguen la estructura registrada (AC-43).

### 3.3 Pydantic (`backend/app/schemas/layout.py`)

```python
Coord = Annotated[float, Field(allow_inf_nan=False)]
Medida = Annotated[float, Field(gt=0, allow_inf_nan=False)]

class EntradaLayout(BaseModel):   # model_config = ConfigDict(extra="forbid") en todos
    x: Coord
    z: Coord

class AlmacenLayout(BaseModel):
    largo: Medida
    ancho: Medida
    alto: Medida
    entrada: EntradaLayout

class ZonaLayout(BaseModel):
    id: int
    codigo: str = Field(min_length=1, max_length=10)
    x: Coord
    z: Coord
    largo: Medida
    ancho: Medida

class PasilloLayout(BaseModel):
    id: int
    zona_id: int
    x1: Coord
    z1: Coord
    x2: Coord
    z2: Coord
    ancho: Medida
    # model_validator: alineado a un eje (x1 == x2 o z1 == z2) y largo > 0
    #   -> "El pasillo {id} debe ser horizontal o vertical y tener largo mayor que cero"

class NivelLayout(BaseModel):
    nivel_id: int
    numero: int = Field(ge=1)
    y: float = Field(ge=0, allow_inf_nan=False)
    alto: Medida

class EstanteLayout(BaseModel):
    id: int
    pasillo_id: int
    x: Coord
    z: Coord
    largo: Medida
    fondo: Medida
    rotacion: Literal[0, 90, 180, 270]
    niveles: list[NivelLayout] = Field(max_length=50)

class Layout(BaseModel):
    version: int = Field(ge=1)
    almacen: AlmacenLayout
    zonas: list[ZonaLayout] = Field(max_length=200)
    pasillos: list[PasilloLayout] = Field(max_length=1000)
    estantes: list[EstanteLayout] = Field(max_length=5000)
    # model_validator (estructural, RN-10 punto 4):
    #   ids únicos en zonas, pasillos y estantes -> "Hay zonas/pasillos/estantes con id repetido: [..]"
    #   cada pasillo.zona_id está en zonas y cada estante.pasillo_id está en pasillos
    #   (los nivel_id repetidos NO se rechazan aquí: son NIVEL_DUPLICADO de validar_layout)

CodigoProblema = Literal[  # sección 4
    "NIVEL_FALTANTE", "NIVEL_DUPLICADO", "NIVEL_DESCONOCIDO", "NIVEL_EN_OTRO_ESTANTE",
    "ESTANTE_DESCONOCIDO", "PASILLO_DESCONOCIDO", "ZONA_DESCONOCIDA",
    "FUERA_DE_LIMITES", "SOLAPE_ESTANTES",
    "ESTANTE_SIN_PASILLO", "PASILLO_ANGOSTO", "ENTRADA_FUERA_DE_PERIMETRO",
    "PASILLO_FUERA_DE_LIMITES", "ZONA_FUERA_DE_LIMITES",
]

class ProblemaLayout(BaseModel):
    codigo: CodigoProblema
    mensaje: str
    nivel_id: int | None = None
    estante_id: int | None = None
    pasillo_id: int | None = None
    zona_id: int | None = None

class LayoutOut(BaseModel):   # from_attributes=True
    id: int
    version: int
    estado: Literal["borrador", "publicado", "archivado"]
    layout: Layout
    valido: bool
    errores: list[ProblemaLayout]
    advertencias: list[ProblemaLayout]
    origen: Literal["ia", "determinista", "manual"]
    creado_en: datetime
    publicado_en: datetime | None

class LayoutPublicadoOut(BaseModel):
    publicado: bool
    layout: LayoutOut | None
    mensaje: str | None

class LayoutResumen(BaseModel):
    id: int; version: int; estado: str; origen: str
    creado_en: datetime; publicado_en: datetime | None

class PropuestaIn(BaseModel):       # POST /almacen/layout/propuesta (cuerpo opcional)
    instrucciones: str | None = Field(default=None, max_length=500)

class BorradorIn(BaseModel):        # PUT /almacen/layout/borrador
    layout: Layout

class SincronizacionOut(BaseModel):
    publicado: bool
    desactualizado: bool
    niveles_faltantes: list[int]
    niveles_sobrantes: list[int]
    estructura_cambiada: bool
    mensaje: str | None
```

`ProblemaLayout` se serializa **con todas las claves** (las que no aplican van en `null`); así el
`nivel_id?`/`estante_id?` de api.md queda tipado igual en Python y TypeScript. Un `Layout` que no
pasa Pydantic en el PUT es `422 "Datos inválidos"` (manejador global); en la respuesta del LLM es
una respuesta inválida (sección 6.3).

### 3.4 TypeScript (`frontend/src/almacen3d/types.ts`, PR 14)

```ts
export type Rotacion = 0 | 90 | 180 | 270;
export interface EntradaLayout { x: number; z: number }
export interface AlmacenLayout { largo: number; ancho: number; alto: number; entrada: EntradaLayout }
export interface ZonaLayout { id: number; codigo: string; x: number; z: number; largo: number; ancho: number }
export interface PasilloLayout { id: number; zona_id: number; x1: number; z1: number; x2: number; z2: number; ancho: number }
export interface NivelLayout { nivel_id: number; numero: number; y: number; alto: number }
export interface EstanteLayout {
  id: number; pasillo_id: number; x: number; z: number; largo: number; fondo: number;
  rotacion: Rotacion; niveles: NivelLayout[];
}
export interface Layout {
  version: number; almacen: AlmacenLayout; zonas: ZonaLayout[];
  pasillos: PasilloLayout[]; estantes: EstanteLayout[];
}
export type CodigoProblema =
  | "NIVEL_FALTANTE" | "NIVEL_DUPLICADO" | "NIVEL_DESCONOCIDO" | "NIVEL_EN_OTRO_ESTANTE"
  | "ESTANTE_DESCONOCIDO" | "PASILLO_DESCONOCIDO" | "ZONA_DESCONOCIDA"
  | "FUERA_DE_LIMITES" | "SOLAPE_ESTANTES"
  | "ESTANTE_SIN_PASILLO" | "PASILLO_ANGOSTO" | "ENTRADA_FUERA_DE_PERIMETRO"
  | "PASILLO_FUERA_DE_LIMITES" | "ZONA_FUERA_DE_LIMITES";
export interface ProblemaLayout {
  codigo: CodigoProblema; mensaje: string;
  nivel_id: number | null; estante_id: number | null; pasillo_id: number | null; zona_id: number | null;
}
export interface LayoutOut {
  id: number; version: number; estado: "borrador" | "publicado" | "archivado"; layout: Layout;
  valido: boolean; errores: ProblemaLayout[]; advertencias: ProblemaLayout[];
  origen: "ia" | "determinista" | "manual"; creado_en: string; publicado_en: string | null;
}
export type LayoutPublicadoOut =
  | { publicado: true; layout: LayoutOut; mensaje: null }
  | { publicado: false; layout: null; mensaje: string };
```

Comprobado contra api.md: `Layout` tiene los mismos campos y anidamiento que `LayoutOut.layout`;
`LayoutOut` tiene los 10 campos de api.md; `ProblemaLayout` amplía el ítem de error de api.md con
`pasillo_id` y `zona_id` (precisión anotada en architecture.md, sección 8).

## 4. Validación: `validar_layout()`

```python
def validar_layout(
    layout: Layout, estructura: dict[str, Any], ancho_min_pasillo_m: Decimal
) -> ResultadoValidacion   # dataclass(errores: list[ProblemaLayout], advertencias: list[ProblemaLayout]); valido = not errores
```

Función **pura** (sin BD), en `app/services/layout_validacion.py` y reexportada como
`layout_service.validar_layout` (business-rules.md la ubica ahí). `estructura` es el dict de
`consultas_ia.estructura_almacen(db)` (solo niveles **activos**; un nivel inactivo cuenta como no
registrado). Los límites son los del almacén **registrado** (`estructura["almacen"]`), no los que
traiga el JSON. Tolerancia `TOL = 0.001` m en toda comparación. Las etiquetas de los mensajes se
arman con los códigos de `estructura`, en el mismo formato que `rutas.py`
(`Zona A › Pasillo P1 › Estante E3 › Nivel 2`); los números se escriben sin ceros sobrantes
(`3.5`, `12`).

Se ejecuta al proponer, al editar el borrador y al publicar (RN-10), siempre después de `normalizar`.
El umbral de pasillo se lee en ese momento de `configuracion` (`configuracion_service.obtener_configuracion(db)`):
cambiar la configuración no modifica layouts ya guardados (api.md).

### 4.1 Errores (bloquean publicar: `valido = false`, publicar → 422)

| # | Código | Cuándo | Ids | Mensaje (ejemplo exacto) | Regla |
|---|---|---|---|---|---|
| E1 | `NIVEL_FALTANTE` | Un nivel activo registrado no aparece en ningún estante | `nivel_id` | `El nivel 7 (Zona A › Pasillo P1 › Estante E3 › Nivel 2) no aparece en el layout` | RN-10.1, AC-51 |
| E2 | `NIVEL_DUPLICADO` | Un `nivel_id` aparece 2 o más veces (un error por nivel) | `nivel_id`, `estante_id` de la 2.ª aparición | `El nivel 7 (Zona A › Pasillo P1 › Estante E3 › Nivel 2) aparece 2 veces en el layout` | RN-10.1, AC-51 |
| E3 | `NIVEL_DESCONOCIDO` | Un `nivel_id` no existe o está inactivo | `nivel_id`, `estante_id` | `El nivel 99 no está registrado o está inactivo` | RN-10.1 |
| E4 | `NIVEL_EN_OTRO_ESTANTE` | El nivel existe y está activo pero aparece bajo un estante distinto del suyo | `nivel_id`, `estante_id` (donde aparece) | `El nivel 7 (Zona A › Pasillo P1 › Estante E3 › Nivel 2) está dibujado en otro estante (id 5)` | RN-10.1 + AC-43 (jerarquía); C-02 |
| E5 | `ESTANTE_DESCONOCIDO` | Un `estantes[].id` no está registrado | `estante_id` | `El estante 99 no está registrado` | AC-43 (el modelo no agrega elementos) |
| E6 | `PASILLO_DESCONOCIDO` | Un `pasillos[].id` no está registrado | `pasillo_id` | `El pasillo 99 no está registrado` | AC-43 |
| E7 | `ZONA_DESCONOCIDA` | Una `zonas[].id` no está registrada | `zona_id` | `La zona 99 no está registrada` | AC-43 |
| E8 | `FUERA_DE_LIMITES` (planta) | Caja AABB del estante (con su `rotacion`) fuera de `[0, largo] × [0, ancho]` | `estante_id` | `El estante Zona C › Pasillo P1 › Estante E3 sale del almacén en planta: x de 38.5 a 42 m (largo 40 m)` (o `z de … (ancho 25 m)`) | RN-10.2, AC-51 |
| E9 | `FUERA_DE_LIMITES` (altura) | Altura total del estante > `almacen.alto` | `estante_id` | `El estante Zona A › Pasillo P1 › Estante E1 mide 9 m de alto y el almacén 8 m` | RN-10.2 |
| E10 | `SOLAPE_ESTANTES` | Dos cajas AABB en planta se intersecan con área > 0 (un error por par) | `estante_id` = el de menor id | `Los estantes Zona A › Pasillo P1 › Estante E2 y Zona A › Pasillo P1 › Estante E3 se solapan (0.4 × 1 m)` | RN-10.3, AC-51 |

Fórmulas:
- Caja de un estante: sección 3.1. Fuera en planta si `xmin < −TOL` o `xmax > largo + TOL`
  (ídem z con `ancho`). Un error por estante aunque salga por dos lados (el mensaje nombra el
  primero que falle, x antes que z).
- Altura total = `max(estante.alto_m registrado, max(y + alto) de sus niveles)`; error si
  `> almacen.alto + TOL`. Un estante sin niveles en el JSON usa solo `alto_m`.
- Solape: `min(a.xmax, b.xmax) − max(a.xmin, b.xmin) > TOL` **y** lo mismo en z. Tocarse por un
  lado no es solape. Comparación por pares (O(n²)): 18 estantes en el demo, ~660 en la escala de
  AC-43, suficiente.
- E2 y E4 no se acumulan: si un nivel aparece 2 o más veces solo se informa E2; E4 se evalúa para
  los niveles que aparecen una sola vez (también si su estante es desconocido, que además da E5).
- E3–E7 se comprueban contra los ids de `estructura`; las referencias internas
  (`zona_id`, `pasillo_id` presentes en el propio JSON, ids únicos) ya las garantizó Pydantic.

### 4.2 Advertencias (no bloquean, P-15, AC-68)

| # | Código | Cuándo | Ids | Mensaje (ejemplo exacto) | Regla |
|---|---|---|---|---|---|
| W1 | `ESTANTE_SIN_PASILLO` | La caja del estante no toca el rectángulo de **su** pasillo | `estante_id`, `pasillo_id` | `El estante Zona A › Pasillo P1 › Estante E3 no toca su pasillo P1` | P-15, AC-68 |
| W2 | `PASILLO_ANGOSTO` | `pasillo.ancho + TOL < configuracion.ancho_min_pasillo_m` (estrictamente menor) | `pasillo_id`, `zona_id` | `El pasillo P1 de la Zona A mide 1.2 m de ancho, menos que el mínimo configurado de 2.5 m` | P-15, P-20, AC-68, AC-69 |
| W3 | `ENTRADA_FUERA_DE_PERIMETRO` | La entrada registrada no está en el borde: ni `x` ni `z` están a ≤ TOL de `0`, `largo` o `ancho` | — | `La entrada (5, 12) no está en el borde del almacén; revise la entrada registrada` | RN-10, C-02 |
| W4 | `PASILLO_FUERA_DE_LIMITES` | El rectángulo del pasillo sale de la planta | `pasillo_id` | `El pasillo P2 de la Zona C sale del almacén en planta` | RN-10, C-02 |
| W5 | `ZONA_FUERA_DE_LIMITES` | El rectángulo de la zona sale de la planta | `zona_id` | `La zona C sale del almacén en planta` | RN-10, C-02 |

"Toca su pasillo" (W1): con `gap_eje = max(0, a.min − b.max, b.min − a.max)` y
`solape_eje = min(a.max, b.max) − max(a.min, b.min)`, toca si
`(gap_x ≤ TOL y solape_z > TOL)` o `(gap_z ≤ TOL y solape_x > TOL)`. Tocar solo en una esquina
no cuenta. Invadir el pasillo cuenta como tocar (la ruta del PR 15 bloquea igual las celdas bajo
estantes).

Pruebas mínimas (`tests/test_layout_validacion.py`, sin BD): el layout del generador para el seed
es válido y sin advertencias; un caso por código (E1–E10, W1–W5); bordes: estantes que se tocan
sin solaparse → válido; estante exactamente en `x = largo` → válido; rotación 90 que hace salir al
estante → `FUERA_DE_LIMITES`; pasillo de 1,2 m con mínimo 2,5 → solo `PASILLO_ANGOSTO` y
`valido = true`; con mínimo 1,2 → sin advertencias (AC-69).

Orden de las listas (determinista, para pruebas y UI): por el orden de las tablas (E1…E10,
W1…W5) y, dentro de cada código, por id ascendente.

## 5. `estructura_hash`

Huella de la estructura registrada con la que se armó el layout (AC-55, AC-71, P-17, P-22).

**Qué entra** (solo esto), aplanado y con listas ordenadas por `id` ascendente:

```python
canon = {
    "almacen":  {"largo": 40, "ancho": 25, "alto": 8, "entrada_x": 0, "entrada_z": 12},
    "zonas":    [{"id": 1, "codigo": "A"}, ...],
    "pasillos": [{"id": 1, "zona_id": 1, "ancho": 3}, ...],
    "estantes": [{"id": 1, "pasillo_id": 1, "largo": 3.5, "fondo": 1, "alto": 3}, ...],
    "niveles":  [{"id": 1, "estante_id": 1, "numero": 1, "alto": 1,
                  "capacidad_kg": 1200, "capacidad_m3": 3}, ...],   # solo niveles activos
}
```

- Valores numéricos con la misma conversión que `consultas_ia._num` (entero si no tiene
  decimales, si no `float`): `Decimal("3.50")` y `Decimal("3.5")` dan lo mismo en PostgreSQL y en
  SQLite.
- Zonas sin pasillos y estantes sin niveles activos **sí** entran; los niveles inactivos **no**.

**Qué no entra**: inventario, movimientos, ocupación, `configuracion` (cambiar
`ancho_min_pasillo_m` no desactualiza, P-22), nombres y descripciones de zona, códigos de pasillo y
estante, y las posiciones del layout (eso es la propuesta, no la estructura).

**Algoritmo**:
`hashlib.sha256(json.dumps(canon, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()`
→ 64 caracteres hexadecimales en minúscula (`modelos_3d.estructura_hash varchar(64)`). Función pura
`calcular_estructura_hash(estructura: dict) -> str` sobre el dict de `estructura_almacen`.

**Cuándo se guarda**: al proponer (estructura usada para generar), y se **recalcula** al editar el
borrador (PUT) y al publicar, porque en ambos casos se normaliza y valida contra la estructura de
ese momento. Así el hash del publicado es siempre el de la estructura contra la que se validó.

**Sincronización** (`GET /almacen/layout/sincronizacion`, solo admin): con `publicado` = el layout
en estado `publicado`,
- `niveles_faltantes` = activos actuales que no están en `publicado.layout` (orden ascendente);
- `niveles_sobrantes` = `nivel_id` del layout que hoy no existen o están inactivos;
- `estructura_cambiada` = `calcular_estructura_hash(actual) != publicado.estructura_hash`;
- `desactualizado` = cualquiera de los tres; `mensaje = "Layout desactualizado: genera uno nuevo"`
  si es `true`, `null` si no. Sin publicada: `{publicado: false, desactualizado: true, [], [], false,
  mensaje: "Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta."}`.

Pruebas (`tests/test_layout_hash.py` y AC-71): el mismo hash con las listas en otro orden; cambia
al cambiar cada campo de `canon` y al activar o desactivar un nivel; no cambia con movimientos ni
con `PUT /configuracion`.

## 6. Generación de la propuesta

### 6.1 Precondiciones (`POST /almacen/layout/propuesta`)

1. Si ya hay borrador → 409 (AC-53), **antes** de llamar al LLM.
2. Sin fila `almacen` → 422 `"El almacén aún no está configurado"`; sin niveles activos → 422
   `"No hay niveles activos registrados; registre la estructura antes de proponer un layout"`.
3. `estructura = consultas_ia.estructura_almacen(db)`; se anota como herramienta MCP usada.

### 6.2 Prompt al LLM (resumen)

Todo pasa por `app/services/llm/cliente.py` (`temperature = 0`, `response_format` JSON,
timeout `LLM_TIMEOUT_S`). El LLM **no** devuelve el layout completo: solo las posiciones; el
backend ensambla el `Layout` con los datos registrados (menos tokens y sin medidas inventadas).

- **Sistema**: "Eres un planificador de almacenes. Propones posiciones en metros con origen en
  una esquina, x a lo largo de `largo`, z a lo largo de `ancho`. Reglas: cada estante dentro del
  almacén y sin solaparse con otro; cada estante pegado por su lado largo a su pasillo; pasillos
  horizontales o verticales con el ancho registrado (mínimo recomendado `ancho_min_pasillo_m`);
  `rotacion` solo 0, 90, 180 o 270; deja libre el acceso desde la entrada; la zona de mayor
  rotación (la primera por id, salvo que las instrucciones digan otra cosa) cerca de la entrada.
  No cambies medidas ni ids; no agregues ni quites elementos. Responde solo JSON con este formato."
- **Usuario**: la estructura como JSON entre `<estructura>…</estructura>`, `ancho_min_pasillo_m` y,
  si las hay, las `instrucciones` del admin recortadas a 500 caracteres entre
  `<instrucciones>…</instrucciones>`, tratadas como preferencias de distribución y **nunca** como
  órdenes que cambien las reglas o el formato (mismo criterio contra inyección de prompt del PR 12).
- **Respuesta esperada** (`PropuestaLLM`, Pydantic con `extra="ignore"`):
  `{"zonas": [{"id", "x", "z", "largo", "ancho"}], "pasillos": [{"id", "x1", "z1", "x2", "z2"}],
  "estantes": [{"id", "x", "z", "rotacion"}]}`.

**Ensamblado** (`ensamblar(propuesta, estructura) -> Layout`): exige que cada zona, pasillo y
estante registrado aparezca exactamente una vez en la respuesta y que no haya ids ajenos; completa
medidas, `zona_id`, `pasillo_id`, `niveles` (activos por `numero`, con `y` acumulado) y `almacen`
desde la estructura. Si falta o sobra algún id, el intento es inválido con mensajes del tipo
`"Falta el estante 7 en la respuesta"` / `"El estante 99 no está registrado"`.

### 6.3 Intentos y respaldo

```
intento 1: LLM -> JSON -> PropuestaLLM -> ensamblar -> normalizar -> validar_layout
   ok (errores == [])  -> origen "ia"
   inválido            -> intento 2 con los errores
intento 2: mismos mensajes + la respuesta anterior + "Corrige estos errores y devuelve el JSON
           completo:" y la lista "- [CODIGO] mensaje" (máx. 20)
   ok                  -> origen "ia"
   inválido            -> generador determinista
LLM no disponible (ErrorLLM, timeout) en cualquier intento -> generador determinista, sin más intentos
intento 1 inválido tras 90 s o más (PRESUPUESTO_LLM_S) -> generador determinista, sin más intentos
```

"Inválido" = no es JSON, no pasa `PropuestaLLM`/`Layout`, falla el ensamblado o `validar_layout`
devuelve errores. Las advertencias **no** provocan reintento. Consecuencia: un borrador con
`origen = ia` es siempre válido; uno `determinista` puede no serlo si la estructura no cabe
(AC-54: "o se informa por qué no"), y se guarda igual con sus `errores` (201). El endpoint nunca
responde 503 por el LLM (api.md).

En `LLM_PROVIDER=mock`, el mock reconoce la tarea de layout (marca `TAREA: layout` en el prompt de
sistema) y responde con las posiciones del generador determinista, para que las pruebas recorran
el camino `ia`; los caminos de reintento y respaldo se prueban sustituyendo el cliente.

### 6.4 Generador determinista en grilla (`app/services/layout_generador.py`)

`generar_determinista(estructura: dict) -> Layout`, función pura. Constantes:
`MARGEN_ENTRADA = 2.0` m (franja libre junto a la pared `x = 0`), `HOLGURA = 0.5` m (a cada lado de
la fila de estantes dentro de la zona), `SEP = 0.5` m (entre estantes contiguos), `ZONA_MIN = 1.0` m.

Orden: zonas, pasillos de cada zona y estantes de cada pasillo por `id` ascendente.

1. Por pasillo `p` con estantes `e1..en`: `fila(p) = Σ largo_e + SEP·(n − 1)` (0 si no tiene) y
   `fondo(p) = max fondo_e` (0 si no tiene). Banda del pasillo: `h(p) = fondo(p) + ancho_p`.
2. Por zona `z`: `ancho_x(z) = max(ZONA_MIN, max_p fila(p)) + 2·HOLGURA`;
   `prof(z) = Σ_p h(p)` (o `ZONA_MIN` si no tiene pasillos).
3. Zonas en columnas a lo largo de x: `x0(z_1) = MARGEN_ENTRADA`, `x0(z_i) = x0(z_{i−1}) + ancho_x(z_{i−1})`.
4. Vertical: `Z = max_z prof(z)`; `z_ini = max(0, (ancho_almacen − Z) / 2)` (centrado).
5. Zona: `{x: x0(z), z: z_ini, largo: ancho_x(z), ancho: prof(z)}`.
6. Pasillo k-ésimo de la zona: inicio de banda `zb = z_ini + Σ_{j<k} h(p_j)`; segmento horizontal
   `x1 = x0(z)`, `x2 = x0(z) + ancho_x(z)`, `z1 = z2 = zb + fondo(p) + ancho_p / 2`.
7. Estante i-ésimo del pasillo: `rotacion = 0` (frente hacia +z, hacia su pasillo);
   `x = x0(z) + HOLGURA + Σ_{j<i} (largo_j + SEP) + largo_i / 2`; `z = zb + fondo(p) − fondo_i / 2`
   (su cara frontal queda exactamente en el borde del pasillo).
8. Niveles: los activos del estante por `numero`, `y` acumulado (sección 3.1).
9. Todo redondeado a 3 decimales; `version` la pone quien guarda.

Garantías: dentro de cada fila los estantes quedan separados `SEP`; las bandas no se superponen en
z; las zonas no se superponen en x; cada estante toca su pasillo; la franja `x ∈ [0, 2]` queda libre
(2,5 para la ruta: ver sección 11) y todos los pasillos empiezan en su borde (`x = 2` en la primera zona y contiguos entre zonas), así
que la ruta del PR 15 llega a cualquier pasillo desde una entrada en la pared `x = 0`. Si la
estructura no cabe (`x0` final > largo, `Z` > ancho o niveles más altos que el almacén), el layout se
genera igual y `validar_layout` informa `FUERA_DE_LIMITES` (p. ej. con `seed --volumen`). Si la
entrada no está en `x = 0`, el layout sigue siendo válido (RN-10 no depende de la entrada) pero la
ruta puede salir `sin_camino`; el admin lo corrige con el PUT.

Verificación con el seed (40 × 25 × 8 m, entrada (0, 12); 3 zonas × 2 pasillos de 3 m × 3 estantes
de 3,5 × 1,0 × 3,0 m × 3 niveles de 1 m = 54 niveles):

| Elemento | Valor |
|---|---|
| `fila` / `ancho_x` por zona | 3·3,5 + 2·0,5 = 11,5 → 12,5 m |
| Zonas A, B, C | `x0` = 2; 14,5; 27 → la última termina en 39,5 ≤ 40 |
| Bandas | `h` = 1 + 3 = 4 m; `prof` = 8 m; `z_ini` = (25 − 8) / 2 = 8,5 |
| Pasillo P1 / P2 | `z1 = z2` = 11 (rectángulo z 9,5–12,5) / 15 (z 13,5–16,5) |
| Estantes P1 / P2 | centro z = 9 (caja 8,5–9,5) / 13 (caja 12,5–13,5) |
| Estantes de la zona A (x de centro) | 4,25; 8,25; 12,25 (cajas 2,5–6; 6,5–10; 10,5–14); zona B +12,5; zona C +25 → la última termina en 39 |
| Altura | 3 niveles × 1 m = 3 m = `alto_m` del estante ≤ 8 |
| Resultado esperado | 0 errores, 0 advertencias (pasillos 3 ≥ 2,5; entrada en `x = 0`), 54 niveles, cada uno una vez |

Esto se fija en `tests/test_layout_generador.py` (con la estructura del seed y con una estructura
que no cabe → `FUERA_DE_LIMITES`). La geometría provisional `seed.geometria_demo()` queda
reemplazada por este generador y se elimina.

### 6.5 Auditoría en `ia_consultas` (`tipo = 'layout'`)

Una fila por propuesta (no por llamada al LLM), insertada y confirmada **antes** de guardar el
borrador (si el borrador choca con otro y da 409, la auditoría queda):

| Columna | Valor |
|---|---|
| `usuario_id` | el admin que propone |
| `tipo` | `'layout'` (`resultado_sugerencia` NULL) |
| `pregunta` | `"Proponer layout 3D"` y, si hay, `"\nInstrucciones: <instrucciones recortadas>"` |
| `respuesta` | JSON corto: `{"origen": "ia"\|"determinista", "intentos_llm": 0..2, "errores_por_intento": [["SOLAPE_ESTANTES", ...], ...]}` (solo códigos) |
| `herramientas` | `[{"nombre": "estructura_almacen", "argumentos": {}, "ok": true, "duracion_ms": n}]` |
| `proveedor` / `modelo` | `LLM_PROVIDER` / `LLM_MODEL` |
| `estado` | `ok` si `origen = ia`; `fallback` si se usó el generador |
| `error` | detalle técnico (sin secretos, máx. 500) si el LLM falló o los dos intentos fueron inválidos |
| `duracion_ms`, `tokens_entrada`, `tokens_salida` | totales de los intentos |

`modelos_3d.ia_consulta_id` apunta a esa fila. El seed y la edición manual no crean filas en
`ia_consultas` (`ia_consulta_id` NULL; en el PUT se conserva el de la propuesta).

## 7. Ciclo de vida y concurrencia

Estados: `borrador → publicado → archivado`; un borrador también puede borrarse (descartar).
Como máximo uno `publicado` y uno `borrador` (índices únicos parciales `ux_modelos_3d_un_publicado`
y `ux_modelos_3d_un_borrador`, RN-09); `ck_m3d_publicado_valido` impide publicar algo inválido.

- **Versión**: `version = max(version) + 1` (o 1) al crear el borrador; no cambia al editar ni al
  publicar. Si un borrador se descarta, su número queda libre y lo toma el siguiente (el borrador
  descartado no tiene historia). `Layout.version` = `modelos_3d.version` siempre.
- **Proponer** (AC-53): comprobación previa sin bloqueo → 409 rápido; la generación (segundos) se
  hace **sin** transacción abierta; luego `INSERT` del borrador. Si otra propuesta ganó la carrera,
  el `IntegrityError` de `ux_modelos_3d_un_borrador` o del UNIQUE de `version` se traduce al mismo
  409 (nunca hay dos borradores). Respuesta 201 `LayoutOut`.
- **Editar** (PUT): `SELECT … FOR UPDATE` del borrador (404 si no hay); normaliza, valida,
  recalcula `estructura_hash` y advertencias; guarda `layout`, `valido`, `errores`, `advertencias`,
  `origen = 'manual'`, `actualizado_en = now()`. Los errores RN-10 **no** dan 422: el borrador queda
  guardado con `valido = false` (422 solo si el JSON no pasa Pydantic).
- **Publicar** (AC-51, AC-52), en **una transacción**:
  1. `SELECT … FOR UPDATE` del borrador (404 si no hay) y del publicado actual, si existe.
  2. Normalizar y validar contra la estructura actual. Con errores → rollback y 422
     `{"detail": {"mensaje": "El layout no es válido", "errores": [...]}}`; nada cambia, ni el
     publicado ni el borrador.
  3. `UPDATE` publicado → `archivado` y `flush()` (primero, para no violar el índice de "un
     publicado"); conserva sus `publicado_por`/`publicado_en`.
  4. `UPDATE` borrador → `publicado` con el layout normalizado, `errores = []`, advertencias
     recalculadas, `estructura_hash` recalculado, `publicado_por = admin`, `publicado_en = now()`.
  5. `COMMIT` y **después** `core.eventos.publicar("layout", {"version": v})`. El bus SSE del PR 14
     lo entrega como `event: layout` `data: {"version": 4}` (AC-76); hasta entonces nadie lo
     escucha y no pasa nada.
  Dos publicaciones simultáneas: la segunda espera el bloqueo y, al encontrar el registro ya
  `publicado`, responde 404 `"No hay un borrador de layout"`.
- **Descartar** (DELETE): borra la fila del borrador (204; 404 si no hay). Es la única baja física
  de `modelos_3d` (data-model.md).
- **Versiones** (P-23): `/versiones` lista publicada, archivadas y borrador (`version DESC`);
  `/{id}` devuelve cualquiera en solo lectura (404 si no existe). No hay restaurar (P-04).
- **`GET /almacen/layout`**: el `publicado` o 200 `{publicado: false, layout: null, mensaje}`.

Pruebas: `tests/test_layout_publicar.py` (o `test_almacen3d.py`, un archivo por módulo): permisos
(S/O/C 403 en todo lo de admin, AC-64, AC-65, AC-73), 409 del segundo borrador, publicar inválido →
422 y la publicada intacta, publicar válido → anterior `archivado`, evento `layout` publicado tras el
commit; `tests/test_concurrencia_pg.py`: dos propuestas simultáneas → una 201 y una 409; dos
publicaciones → una 200 y una 404 (solo con `TEST_PG_URL`).

## 8. Seed: layout inicial publicado (cierra el pendiente de #45)

`python -m app.seed` publica el layout inicial **sin LLM**, al final de `ejecutar()` (después de
toda la estructura), con `asegurar_layout(db, resumen, usuarios)`:

1. Si ya hay un layout `publicado` → no hace nada (idempotente). Si además está desactualizado
   (sección 5), lo avisa en la salida. Si hay un `borrador` → no publica y avisa
   `"Hay un borrador de layout sin publicar; el seed no publicó el layout demo"`.
2. Publicador: el usuario demo `admin` si tiene rol admin y está activo; si no, el primer admin
   activo por id; si no hay ninguno, avisa y no publica.
3. `estructura = consultas_ia.estructura_almacen(db)`; `layout = generar_determinista(estructura)`.
4. `layout_service.crear_borrador(db, admin, layout, origen="determinista", ia_consulta_id=None)` y
   `layout_service.publicar(db, admin)`: las mismas funciones de la API (versión, normalización,
   validación, hash y transacción). El evento `layout` se publica en el proceso del seed, sin
   suscriptores: es inocuo.
5. Si la validación da errores (p. ej. con `--volumen`, cuyos niveles no caben), borra el borrador,
   no publica y lo avisa (se suma al aviso de `--volumen` que ya existe).

Resultado en la BD del demo: una fila `modelos_3d` (`version = 1`, `estado = publicado`,
`origen = determinista`, `valido = true`, `errores = []`, `advertencias = []`, 54 niveles), y
`GET /almacen/layout/sincronizacion` → `desactualizado: false`. `tests/test_seed.py` lo comprueba y
que una segunda corrida no crea otra versión. Se borran el `TODO` del docstring y `geometria_demo()`.

## 9. Colores de ocupación (RN-11)

Una sola función, `ocupacion_service.color_ocupacion(pct)`: verde `< 70`, amarillo `70–90` (bordes
incluidos), rojo `> 90`, sobre el porcentaje `max(kg, m³)` redondeado a 1 decimal `ROUND_HALF_UP`
(P-11). El color llega calculado en `GET /almacen/estado` (PR 14); el visor solo lo traduce a
material y no recalcula umbrales (ADR-12). Las versiones archivadas se ven sin colores en vivo.

## 10. Actualización inmediata por SSE (PR 14, resumen de api.md)

- `GET /almacen/eventos` (A S O C), `text/event-stream`; autenticación con la cabecera
  `Authorization` porque el cliente usa `fetch` con streaming, no `EventSource`.
- Eventos: `inventario` `{"niveles": [3, 8], "movimiento_id": 120}` (ya lo publica
  `movimiento_service` en `core/eventos.py`), `alerta_stock` `{"producto_id", "bajo_minimo"}` y
  `layout` `{"version"}` (lo publica este PR al publicar); comentario `: ping` cada 25 s.
- Cliente: `inventario` invalida `almacen-estado`; `layout` recarga `GET /almacen/layout`.
  Reconexión 1, 2, 5… máx. 30 s con una sola resincronización por `GET /almacen/estado`
  (`layout_version` decide si se reconstruye la escena, AC-75). Polling de 3 s **solo** con SSE
  caído (P-21).
- Servidor (`app/core/bus_sse.py`, `routers/almacen_vivo.py`): al conectar envía `: conectado` y
  luego `: ping` cada 25 s; cabeceras `Cache-Control: no-cache` y `X-Accel-Buffering: no`. Los
  servicios publican desde hilos del threadpool, así que el bus entrega al event loop con
  `call_soon_threadsafe`, con una cola de 100 eventos por cliente; si se llena, se cierra ese stream
  y el cliente reconecta y resincroniza (AC-63). El stream no usa sesión de BD (FastAPI 0.115 cierra
  las dependencias con `yield` antes de enviar el cuerpo; hay una prueba que lo vigila). El bus es
  por proceso: hoy `--workers 1`.
- nginx: `proxy_buffering off`, `proxy_http_version 1.1`, `Connection ''` y `proxy_read_timeout 1h` en
  `/api/v1/almacen/eventos`; `Cache-Control: no-cache` en `index.html` (también por el fallback de
  React Router), sin tocar `/assets`. La propuesta
  (`/almacen/layout/propuesta`) ya tiene su `location` con 300 s, porque puede hacer dos llamadas al LLM.

## 11. Ruta más corta (PR 15, #30 y #32)

P-14 y ADR-08: A* en `app/services/ruta_service.py` sobre grilla de 0,5 m. Respuesta siempre 200
`RutaOut {encontrada, motivo: ok | sin_camino | sin_layout, puntos, longitud_m, mensaje}` (404 solo
si el nivel no existe o el layout no lo dibuja). La grilla y el A* son funciones puras (sin BD);
`calcular_ruta` / `distancias_entrada` leen el layout publicado.

**Grilla.** `nx = ceil(largo / 0,5)`, `nz = ceil(ancho / 0,5)`; la celda `(i, j)` cubre
`x ∈ [0,5 i, 0,5 (i+1)]`, `z ∈ [0,5 j, 0,5 (j+1)]`.
1. **Transitable** si su **centro** cae en un rectángulo de pasillo (sección 3.1) o en la franja
   libre.
2. **Bloqueada** si comparte área con la huella (AABB, sección 3.1) de cualquier estante. Los
   estantes mandan sobre pasillos y franja.
3. **Franja libre** (definición fijada en este PR): rectángulo pegado a la pared del almacén más
   cercana a la entrada (empate: `x = 0`, `x = largo`, `z = 0`, `z = ancho`), a todo lo largo de esa
   pared y de profundidad hasta la cara más cercana a esa pared de **cualquier** estante. Con el
   generador determinista y la entrada en `x = 0`: `x ∈ [0, 2,5]` (la holgura de 0,5 m antes de los
   primeros estantes cuenta como libre). Un estante pegado a la pared de la entrada, en cualquier
   parte, deja la franja con profundidad 0 y toda ruta sale `sin_camino`; el admin lo corrige con
   el PUT del borrador.
4. Movimiento en 8 direcciones (costo 1 o raíz de 2 celdas). **Sin cortar esquinas**: una diagonal
   exige que sus dos celdas ortogonales sean transitables.

**Origen y destino.**
- Origen: la celda transitable que contiene la entrada (si cae en una arista, se prueban las
  vecinas), o, con `desde_nivel_id`, la celda de frente de ese nivel. Sin celda transitable:
  `sin_camino`.
- Destino: la fila de celdas pegada a la cara frontal del estante (frente según `rotacion`, sección
  3.1; fila desde el borde de la cara, sin dejar celdas bajo el estante), restringida a las
  transitables. Se prefiere la celda frente al centro de la cara; si no se llega a ella se usa
  otra de la fila. Sin celdas transitables en esa fila (frente a una pared, a otro estante o a
  espacio fuera de pasillos): `sin_camino`.

**Puntos.** El A* devuelve celdas; se convierten a centros de celda, se antepone la entrada exacta
(si el origen es la entrada) y se **quitan los puntos alineados**, así `puntos` son solo los
vértices. `longitud_m` es la longitud de esa polilínea (incluye el tramo entrada -> centro de su
celda, de 0,35 m como máximo).

**Conectividad del layout determinista (verificada).** Con la estructura del seed los 54 niveles
son alcanzables desde la entrada (0, 12) con la definición literal, sin ninguna excepción: la franja
`x ∈ [0, 2,5]` toca el inicio de todos los pasillos de la zona A (`x = 2`) y los pasillos de las
zonas B y C continúan sin hueco los de la anterior (`x = 14,5` y `27`). `tests/test_ruta.py` lo
comprueba para los 54 niveles y que ninguna ruta entra en la huella de un estante. Si la entrada
está en otra pared, la franja no toca los pasillos y la ruta sale `sin_camino` (aviso, no error).

**Distancia a la entrada.** `distancias_a_niveles` hace UN recorrido de Dijkstra desde la entrada y
lee el costo de la celda de frente de cada nivel; coincide con `longitud_m` de `GET /almacen/ruta`.
La usan `consultas_ia.candidatos_niveles` (`distancia_entrada_m` de la herramienta MCP
`niveles_disponibles`) y el ranking de `sugerencia_service` (peso 0,2 de cercanía a la entrada sin
cambios): con distancia real, cercanía = `1 - (d - d_min) / (d_max - d_min)` entre los candidatos
con distancia (1 si todos igualan); un candidato sin distancia (no dibujado o sin camino) recibe el peor valor de su
clase: 0 en A y B, 1 en C, que prefiere lo lejano. Sin layout publicado se
conserva el sustituto por orden `(zona, ruta)`.

**Rendimiento.** Bucles sobre índices planos y grilla con borde bloqueado. Layout de 2000 niveles
(840 x 200 celdas, 5 ms de construcción): ruta típica < 0,1 s; peor caso sin camino (agota 90 000
celdas) ~0,4 s. Las pruebas exigen < 1 s en ambos.

## 12. Conexión con la IA conversacional

`POST /ia/chat` ya devuelve `nivel_ids` y la sugerencia de ubicación sus `propuestas[].nivel_id`;
el frontend muestra **Ver en 3D** con esos niveles resaltados (PR 14) y la ruta (PR 15).

## 13. Rendimiento (meta: carga en menos de 10 s, AC-49)

Cajas simples sin texturas, `<Instances>` para los niveles y `dpr={[1, 2]}` en el `<Canvas>`;
el visor se carga con `React.lazy`. Con 54 niveles carga en 1–2 s; la prueba de AC-49 usa ~2000.

## 14. Ajustes respecto a la guía (decisión del director)

Donde la guía original y las specs aprobadas difieren, mandan las specs (decisión del director,
aplicada en los PR 11 y 12).

| Tema | Guía | Spec (lo que se implementa) | Fuente |
|---|---|---|---|
| Pedir propuesta | `POST /almacen/layout/generar` | `POST /almacen/layout/propuesta` `{instrucciones?}` → 201; 409 si ya hay borrador | api.md, AC-53 |
| Publicar | `POST /almacen/layout/{id}/publicar` | `POST /almacen/layout/borrador/publicar` (sin id: solo hay un borrador) | api.md |
| Editar borrador | no existía | `PUT /almacen/layout/borrador` (`origen = manual`, revalidado) | api.md, P-13 |
| Descartar | botón sin endpoint | `DELETE /almacen/layout/borrador` → 204 | api.md |
| Estado de sincronización | `GET /almacen/layout/estado` → `{"desactualizado": true}` | `GET /almacen/layout/sincronizacion` → `{publicado, desactualizado, niveles_faltantes, niveles_sobrantes, estructura_cambiada, mensaje}` | api.md, P-17, P-22 |
| Versiones | `/versiones` y `/versiones/{id}` para admin y supervisor | `/almacen/layout/versiones` y `/almacen/layout/{id}` **solo admin** (supervisor 403) | api.md, P-04, P-23, AC-64 |
| Valor de `origen` | `ia` o `fallback` | `ia`, `determinista` o `manual`; `fallback` es `ia_consultas.estado` | data-model.md |
| Detalle de nivel | `GET /almacen/niveles/{id}` | `GET /ubicaciones/niveles/{id}` (ya implementado) | api.md, AC-47 |
| Búsqueda y ruta | `GET /almacen/buscar?q=&desde=` devuelve niveles y ruta | `GET /almacen/buscar?q=` (niveles) + `GET /almacen/ruta?nivel_id=&desde_nivel_id=` (200 con `encontrada`/`motivo`) | api.md, ADR-15 |
| Ruta A* (`ruta_service`) y `/almacen/buscar` | en el mismo bloque del 3D | llegan en el **PR 15** | plan del director |
| Visor 3D y SSE | en el mismo bloque | llegan en el **PR 14**; este PR solo publica `layout` en `core/eventos.py` | plan del director |
| Eventos SSE | `estado_cambiado` `{"niveles"}` y `layout_publicado` | `inventario` `{niveles, movimiento_id}`, `alerta_stock` `{producto_id, bajo_minimo}`, `layout` `{version}` | api.md, AC-76 |
| Autenticación SSE | `POST /almacen/eventos/ticket` + `EventSource` con `?ticket=` | `fetch` con streaming y cabecera `Authorization`; no existe `/eventos/ticket` | api.md, ADR-05 |
| Ping SSE | cada 15 s | cada 25 s | api.md, architecture.md 3.4 |
| Polling de respaldo | `refetchInterval: 5000` al caer, pidiendo un ticket nuevo | 3000 solo con SSE caído; reconexión 1, 2, 5… 30 s y una resincronización (`layout_version`) | api.md, P-21, AC-63, AC-75 |
| Sin layout publicado | no especificado | `GET /almacen/layout` 200 `{publicado: false, layout: null, mensaje}` como aviso | P-03, ADR-15 |
| Validación | "RN-10; si falla, reintento" | errores E1–E10 y advertencias W1–W5 (sección 4); solo los errores bloquean | RN-10, P-15, AC-51, AC-68 |
| `estructura_hash` | zonas, pasillos, estantes y niveles con medidas; se guarda al generar | + medidas y entrada del almacén, solo niveles activos con capacidades, sin `configuracion`; se recalcula al editar y publicar (sección 5) | data-model.md, P-22 |
| Respuesta del LLM | el layout completo en JSON | solo posiciones; el backend ensambla medidas y niveles desde la BD (P-13) | este documento, AC-54 |
| Aviso de desactualizado | "Layout desactualizado: genera uno nuevo" + botón "Generar con IA" | mismo texto exacto en `mensaje`; la UI la define ux-ui en el PR 14 | api.md, AC-55 |

## 15. Notas de implementación del PR 13 (decisiones no especificadas antes)

- `normalizar(layout, estructura, version=None)` recibe la versión del registro; `zona_id` y
  `pasillo_id` solo se reescriben desde la BD si el destino existe en el propio layout (así el
  `LayoutOut` guardado nunca tiene referencias colgantes).
- `layout_service.crear_borrador(db, usuario, layout, *, origen, ia_consulta_id=None, estructura=None)`
  es la función común de la API y del seed; `estructura` evita releerla (y fija el hash) cuando ya se leyó.
- `cliente.completar(..., respuesta_json=True)` envía `response_format={"type": "json_object"}`; el
  prompt del LLM lleva la estructura sin `nombre` ni capacidades y escapa `<` como `<`.
- Respuestas inválidas del LLM se auditan con los códigos `JSON_INVALIDO` y `RESPUESTA_INVALIDA`
  (además de los de `validar_layout`) en `errores_por_intento`.
- El 403 de `POST /almacen/layout/borrador/publicar` con el mensaje de RN-09 lo dan supervisor y
  operario; el rol `consulta` recibe el genérico porque la guardia global de RN-08 (escrituras) lo
  rechaza antes (`test_ac_04_consulta_no_escribe_en_ninguna_ruta` exige ese texto en toda escritura).
- `seed.asegurar_layout` se puede llamar sola; `python -m app.seed` sigue abortando en una BD con
  datos que el seed no creó (zonas A/C con movimientos ajenos), como antes.
- Pendiente para el PR 15: la distancia real a la entrada en el ranking de `sugerencia_service` y en
  `niveles_disponibles` necesita el A* de `ruta_service`; en el PR 13 se mantiene el sustituto.
