import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CLAVE_BUSQUEDA, CLAVE_ESTADO, CLAVE_NIVEL } from './almacen'
import { apiFetch } from './cliente'
import { CLAVE_DASHBOARD, type TipoMovimiento } from './dashboard'
import type { Pagina } from './tipos'

export type TipoRegistrable = Exclude<TipoMovimiento, 'AJUSTE'>

export interface Movimiento {
  id: number
  tipo: TipoMovimiento
  producto: { id: number; sku: string; nombre: string }
  cantidad: number
  origen: { id: number; ruta: string } | null
  destino: { id: number; ruta: string } | null
  sugerencia_id: number | null
}

export interface MovimientoIn {
  tipo: TipoRegistrable
  producto_id: number
  cantidad: number
  origen_nivel_id?: number
  destino_nivel_id?: number
}

export interface ProductoBusqueda {
  id: number
  sku: string
  nombre: string
  unidad_medida: string
  permite_decimales: boolean
  stock_total: number
}

export interface NivelUbicacion {
  id: number
  ruta: string
  activo: boolean
}

export interface StockProducto {
  producto: { id: number; sku: string; nombre: string }
  total: number
  sin_stock: boolean
  ubicaciones: { nivel_id: number; ruta: string; cantidad: number }[]
}

/** Quien cambie el stock invalida el dashboard y el stock (también las alertas se derivan de ahí). */
export const CLAVE_STOCK = ['stock'] as const

export function useInvalidarStock() {
  const qc = useQueryClient()
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: CLAVE_DASHBOARD }),
      qc.invalidateQueries({ queryKey: CLAVE_STOCK }),
      // El visor 3D (también el de las sugerencias) debe ver el cambio de color sin esperar al SSE.
      qc.invalidateQueries({ queryKey: CLAVE_ESTADO }),
      qc.invalidateQueries({ queryKey: CLAVE_NIVEL }),
      qc.invalidateQueries({ queryKey: CLAVE_BUSQUEDA }),
    ])
}

export function useBuscarProductos(q: string) {
  const termino = q.trim()
  return useQuery({
    queryKey: ['productos', 'buscar', termino],
    queryFn: () =>
      apiFetch<Pagina<ProductoBusqueda>>(`/productos?q=${encodeURIComponent(termino)}&activo=true&tamano=8`),
    enabled: termino.length >= 2,
  })
}

export function useNiveles() {
  return useQuery({
    queryKey: ['ubicaciones', 'niveles'],
    queryFn: () => apiFetch<NivelUbicacion[]>('/ubicaciones/niveles'),
    staleTime: 60_000,
  })
}

export function useStockProducto(productoId: number | undefined) {
  return useQuery({
    queryKey: [...CLAVE_STOCK, 'producto', productoId],
    queryFn: () => apiFetch<StockProducto>(`/stock/productos/${productoId}`),
    enabled: productoId !== undefined,
  })
}

export function useRegistrarMovimiento() {
  const invalidar = useInvalidarStock()
  return useMutation({
    mutationFn: (datos: MovimientoIn) =>
      apiFetch<Movimiento>('/movimientos', { method: 'POST', body: JSON.stringify(datos) }),
    onSuccess: () => invalidar(),
  })
}
