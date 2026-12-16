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

// Locale fijo y agrupación siempre activa: "es" por defecto no agrupa cifras de 4 dígitos.
const LOCALE = 'es-ES'
const formato = (min: number, max: number) =>
  new Intl.NumberFormat(LOCALE, { useGrouping: 'always', minimumFractionDigits: min, maximumFractionDigits: max })

const F_PCT = formato(1, 1)
const F_PESO_VOLUMEN = formato(0, 2)
const F_CANTIDAD = formato(0, 3)
const F_METROS = formato(0, 1)

export const pct1 = (n: number) => `${F_PCT.format(n)} %`
export const kg = (n: number) => `${F_PESO_VOLUMEN.format(n)} kg`
export const m3 = (n: number) => `${F_PESO_VOLUMEN.format(n)} m³`
/** Cantidades de stock/movimientos (hasta 3 decimales, como el backend). */
export const num = (n: number) => F_CANTIDAD.format(n)
export const fechaLocal = (iso: string) => new Date(iso).toLocaleString(LOCALE)

export const metros = (n: number) => `${F_METROS.format(n)} m`
