// Esquema del layout 3D. Refleja backend/app/schemas/layout.py y specs/almacen-3d.md (sección 3.4).
// Unidades: metros. Origen en una esquina del almacén; y = altura; la planta es el plano x-z.

export type Rotacion = 0 | 90 | 180 | 270

export interface EntradaLayout {
  x: number
  z: number
}

export interface AlmacenLayout {
  largo: number
  ancho: number
  alto: number
  entrada: EntradaLayout
}

/** Rectángulo de planta con esquina mínima (x, z): `largo` sobre x, `ancho` sobre z. */
export interface ZonaLayout {
  id: number
  codigo: string
  x: number
  z: number
  largo: number
  ancho: number
}

/** Segmento central (x1, z1) -> (x2, z2) alineado a un eje, con `ancho` total. */
export interface PasilloLayout {
  id: number
  zona_id: number
  x1: number
  z1: number
  x2: number
  z2: number
  ancho: number
}

/** `y` = altura de la base del nivel sobre el piso; `numero` 1 = abajo. */
export interface NivelLayout {
  nivel_id: number
  numero: number
  y: number
  alto: number
}

/** (x, z) es el CENTRO de la huella del estante; `rotacion` en grados sobre el eje y. */
export interface EstanteLayout {
  id: number
  pasillo_id: number
  x: number
  z: number
  largo: number
  fondo: number
  rotacion: Rotacion
  niveles: NivelLayout[]
}

export interface Layout {
  version: number
  almacen: AlmacenLayout
  zonas: ZonaLayout[]
  pasillos: PasilloLayout[]
  estantes: EstanteLayout[]
}

export type CodigoProblema =
  | 'NIVEL_FALTANTE'
  | 'NIVEL_DUPLICADO'
  | 'NIVEL_DESCONOCIDO'
  | 'NIVEL_EN_OTRO_ESTANTE'
  | 'ESTANTE_DESCONOCIDO'
  | 'PASILLO_DESCONOCIDO'
  | 'ZONA_DESCONOCIDA'
  | 'FUERA_DE_LIMITES'
  | 'SOLAPE_ESTANTES'
  | 'ESTANTE_SIN_PASILLO'
  | 'PASILLO_ANGOSTO'
  | 'ENTRADA_FUERA_DE_PERIMETRO'
  | 'PASILLO_FUERA_DE_LIMITES'
  | 'ZONA_FUERA_DE_LIMITES'

export type ColorOcupacion = 'verde' | 'amarillo' | 'rojo'

/** GET /almacen/estado: el color ya viene calculado por el backend (RN-11). */
export interface EstadoNivel {
  nivel_id: number
  carga_kg: number
  carga_m3: number
  ocupacion_pct: number
  color: ColorOcupacion
}

export interface EstadoAlmacen {
  generado_en: string
  layout_version: number | null
  niveles: EstadoNivel[]
}

/** Etiquetas legibles (códigos registrados) que el layout no trae: id -> código. */
export interface Etiquetas {
  pasillos: Record<number, string>
  estantes: Record<number, string>
}

/** Punto (x, z) de la ruta en metros; la altura la pone el visor. Solo vienen de GET /almacen/ruta. */
export type PuntoRuta = readonly [number, number]

/** Nivel sugerido por la IA con su número (1, 2, 3) igual al de la tarjeta (AC-46). */
export interface NivelSugerido {
  nivelId: number
  orden: number
}
