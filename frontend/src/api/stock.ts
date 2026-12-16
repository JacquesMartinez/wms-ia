// Disponibilidad (AC-23, AC-29): GET /stock/buscar. Solo lectura.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiFetch } from './cliente'
import { CLAVE_STOCK } from './movimientos'

export interface UbicacionStock {
  nivel_id: number
  zona: string
  pasillo: string
  estante: string
  nivel: number
  /** "Zona A › Pasillo 2 › Estante 3 › Nivel 1" */
  ruta: string
  cantidad: number
}

export interface StockProductoBuscado {
  producto: { id: number; sku: string; nombre: string }
  total: number
  sin_stock: boolean
  ubicaciones: UbicacionStock[]
}

export const MIN_BUSQUEDA_STOCK = 2
/** Máximo de productos por búsqueda: si llegan todos, la pantalla avisa de que puede haber más. */
export const LIMITE_BUSQUEDA_STOCK = 20

/** Cuelga de CLAVE_STOCK: registrar o corregir un movimiento (useInvalidarStock) la refresca. */
export function useBuscarStock(q: string) {
  const termino = q.trim()
  return useQuery({
    queryKey: [...CLAVE_STOCK, 'buscar', termino],
    queryFn: ({ signal }) => apiFetch<StockProductoBuscado[]>(`/stock/buscar?q=${encodeURIComponent(termino)}&limite=${LIMITE_BUSQUEDA_STOCK}`, { signal }),
    enabled: termino.length >= MIN_BUSQUEDA_STOCK,
    placeholderData: keepPreviousData,
  })
}
