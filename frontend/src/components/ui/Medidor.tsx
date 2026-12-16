import type { ColorOcupacion } from '../../api/dashboard'

const RELLENO: Record<ColorOcupacion, string> = { verde: 'bg-green-600', amarillo: 'bg-yellow-500', rojo: 'bg-red-600' }
const PISTA: Record<ColorOcupacion, string> = { verde: 'bg-green-100', amarillo: 'bg-yellow-100', rojo: 'bg-red-100' }

/**
 * Barra de proporción. Es decorativa (aria-hidden): el valor siempre va escrito al lado.
 * El color llega del backend (RN-11); aquí no se recalcula.
 */
export function Medidor({ pct, color, grande = false }: { pct: number; color?: ColorOcupacion; grande?: boolean }) {
  const ancho = `${Math.min(100, Math.max(0, pct))}%`
  return (
    <div aria-hidden="true" className={`w-full overflow-hidden rounded-full ${grande ? 'h-2.5' : 'h-1.5'} ${color ? PISTA[color] : 'bg-marca-100'}`}>
      <div className={`h-full rounded-full ${color ? RELLENO[color] : 'bg-marca-500'}`} style={{ width: ancho }} />
    </div>
  )
}
