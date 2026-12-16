// Historial de movimientos (AC-22) y corrección con AJUSTE (AC-20, AC-21, AC-61).
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './cliente'
import type { MovimientoReciente, TipoMovimiento } from './dashboard'
import { useInvalidarStock } from './movimientos'
import type { Pagina } from './tipos'

/** MovimientoOut completo (specs/api.md). */
export interface MovimientoHistorial extends MovimientoReciente {
  movimiento_ref_id: number | null
  motivo: string | null
  sugerencia_id: number | null
  ajustado_por_id: number | null
}

export interface FiltrosHistorial {
  tipo: TipoMovimiento | ''
  /** Fechas `YYYY-MM-DD` del selector; se envían como instantes ISO de la zona del navegador. */
  desde: string
  hasta: string
  /** SKU o nombre; se resuelve a producto_id con GET /productos?q= solo si hay un único producto. */
  productoId: number | null
  pagina: number
  tamano: number
}

export const CLAVE_HISTORIAL = ['movimientos', 'historial'] as const

/** El campo de fecha deja escribir años de 5 o 6 dígitos: `toISOString` lanzaría un error con ellos. */
export const fechaValida = (fecha: string): boolean => /^\d{4}-\d{2}-\d{2}$/.test(fecha) && !Number.isNaN(Date.parse(fecha))

export function inicioDelDia(fecha: string): string {
  return new Date(`${fecha}T00:00:00`).toISOString()
}

export function finDelDia(fecha: string): string {
  return new Date(`${fecha}T23:59:59.999`).toISOString()
}

export function useHistorial(f: FiltrosHistorial) {
  const q = new URLSearchParams({ pagina: String(f.pagina), tamano: String(f.tamano) })
  if (f.tipo) q.set('tipo', f.tipo)
  if (fechaValida(f.desde)) q.set('desde', inicioDelDia(f.desde))
  if (fechaValida(f.hasta)) q.set('hasta', finDelDia(f.hasta))
  if (f.productoId !== null) q.set('producto_id', String(f.productoId))
  return useQuery({
    queryKey: [...CLAVE_HISTORIAL, q.toString()],
    queryFn: () => apiFetch<Pagina<MovimientoHistorial>>(`/movimientos?${q.toString()}`),
    placeholderData: keepPreviousData,
  })
}

/** POST /movimientos/{id}/corregir: ajuste total (sin cantidad) que invierte el original. */
export function useCorregirMovimiento() {
  const qc = useQueryClient()
  const invalidarStock = useInvalidarStock()
  return useMutation({
    mutationFn: ({ id, motivo }: { id: number; motivo: string }) =>
      apiFetch<MovimientoHistorial>(`/movimientos/${id}/corregir`, { method: 'POST', body: JSON.stringify({ motivo }) }),
    // Stock, dashboard y 3D (useInvalidarStock) más la propia tabla del historial.
    // También tras un error: con un 409 otra persona ya lo corrigió y la fila debe actualizarse.
    onSettled: () => Promise.all([invalidarStock(), qc.invalidateQueries({ queryKey: CLAVE_HISTORIAL })]),
  })
}
