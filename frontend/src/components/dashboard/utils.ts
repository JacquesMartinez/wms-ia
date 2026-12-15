import type { ColorOcupacion } from '../../api/dashboard'

/** RN-11: verde < 70, amarillo 70–90, rojo > 90 (el color real lo calcula el backend). */
export const HEX_COLOR: Record<ColorOcupacion, string> = {
  verde: '#16a34a',
  amarillo: '#eab308',
  rojo: '#dc2626',
}

export const CLASE_COLOR: Record<ColorOcupacion, string> = {
  verde: 'border-green-600 bg-green-50 text-green-800',
  amarillo: 'border-yellow-500 bg-yellow-50 text-yellow-800',
  rojo: 'border-red-600 bg-red-50 text-red-800',
}

export const pct1 = (n: number) => `${n.toLocaleString('es', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`
export const num = (n: number) => n.toLocaleString('es', { maximumFractionDigits: 3 })
export const fechaLocal = (iso: string) => new Date(iso).toLocaleString('es')
