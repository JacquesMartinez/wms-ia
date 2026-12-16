import { fechaLegible } from '../historial/utils'

export const ETIQUETA_ORIGEN = { ia: 'IA', determinista: 'Determinista', manual: 'Manual' } as const

export function fecha(iso: string | null): string {
  return iso ? fechaLegible(iso) : '—'
}
