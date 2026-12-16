import type { TipoMovimiento } from '../../api/dashboard'

export const TIPOS_MOVIMIENTO: TipoMovimiento[] = ['ENTRADA', 'SALIDA', 'TRASLADO', 'AJUSTE']

const FECHA = new Intl.DateTimeFormat('es-ES', { dateStyle: 'short', timeStyle: 'short' })

export function fechaLegible(iso: string): string {
  return FECHA.format(new Date(iso))
}

/** Sentido del movimiento en una sola línea: "Origen › Destino". */
export function ubicacionesDe(m: { origen: { ruta: string } | null; destino: { ruta: string } | null }): string {
  if (m.origen && m.destino) return `${m.origen.ruta}  →  ${m.destino.ruta}`
  if (m.origen) return `Sale de ${m.origen.ruta}`
  if (m.destino) return `Entra a ${m.destino.ruta}`
  return '—'
}
