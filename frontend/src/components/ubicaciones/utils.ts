import type { Estante, Nivel, Pasillo, Zona } from '../../api/ubicaciones'

/** Qué ventana está abierta en la pantalla de Ubicaciones. Sin el elemento a editar, se crea uno nuevo. */
export type Dialogo =
  | { tipo: 'almacen' }
  | { tipo: 'zona'; zona?: Zona }
  | { tipo: 'pasillo'; zona: Zona; pasillo?: Pasillo }
  | { tipo: 'estante'; pasillo: Pasillo; estante?: Estante }
  | { tipo: 'nivel'; estante: Estante; nivel?: Nivel }
  | { tipo: 'eliminar'; objetivo: Objetivo }

export interface Objetivo {
  recurso: 'zonas' | 'pasillos' | 'estantes' | 'niveles'
  id: number
  /** "la zona A", "el pasillo P1"... */
  nombre: string
  /** Lo que contiene y hay que eliminar antes, si hay algo: "2 pasillos". */
  contiene: string | null
}

export function contar(n: number, singular: string, plural = `${singular}s`): string {
  return `${n} ${n === 1 ? singular : plural}`
}

/** Siguiente de la serie: P1, P2 -> P3; E08, E09 -> E10. Sin serie que seguir, `inicial`. */
export function siguienteCodigo(codigos: string[], inicial: string): string {
  let mayor: { prefijo: string; n: number; ancho: number } | null = null
  for (const c of codigos) {
    const m = /^(.*?)(\d+)$/.exec(c)
    if (m && (!mayor || Number(m[2]) > mayor.n)) mayor = { prefijo: m[1], n: Number(m[2]), ancho: m[2].length }
  }
  return mayor ? mayor.prefijo + String(mayor.n + 1).padStart(mayor.ancho, '0') : inicial
}
