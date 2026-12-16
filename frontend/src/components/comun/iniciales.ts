/** "Ana María Pérez" → "AP": primera letra del primer y del último nombre. */
export function iniciales(nombre: string): string {
  const partes = nombre.trim().split(/\s+/).filter(Boolean)
  const letras = partes.length > 1 ? [partes[0], partes[partes.length - 1]] : partes
  return letras.map((p) => p[0].toLocaleUpperCase('es')).join('')
}
