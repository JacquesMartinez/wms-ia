/** `?niveles=6,20` -> [6, 20]. Ignora lo que no sea un id entero positivo y repetidos. */
export function parsearNiveles(valor: string | null): number[] {
  if (!valor) return []
  const ids = valor
    .split(',')
    .map((t) => t.trim())
    .filter((t) => /^\d+$/.test(t))
    .map(Number)
    .filter((n) => n > 0)
  return [...new Set(ids)]
}


export const RUTA_ALMACEN_3D = '/almacen/3d'

/** Ruta del visor con los niveles resaltados: `/almacen/3d?niveles=6,20`. */
export function rutaVer3D(nivelIds: readonly number[]): string {
  return nivelIds.length > 0 ? `${RUTA_ALMACEN_3D}?niveles=${nivelIds.join(',')}` : RUTA_ALMACEN_3D
}
