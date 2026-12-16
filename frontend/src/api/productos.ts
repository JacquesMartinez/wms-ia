// Catálogo de productos: GET/POST/PATCH /productos (HU-05, HU-06). Escriben admin y supervisor.
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './cliente'
import { useInvalidarStock } from './movimientos'
import type { Pagina } from './tipos'

export interface ProductoDatos {
  nombre: string
  categoria: string
  unidad_medida: string
  largo_m: number
  ancho_m: number
  alto_m: number
  peso_kg: number
  stock_minimo: number
  permite_decimales: boolean
}

export interface ProductoNuevo extends ProductoDatos {
  sku: string
}

export interface Producto extends ProductoNuevo {
  id: number
  volumen_m3: number
  activo: boolean
  stock_total: number
  bajo_minimo: boolean
}

export interface FiltrosProductos {
  q: string
  categoria: string
  activo: '' | 'true' | 'false'
  pagina: number
  tamano: number
}

/** Cuelga también de aquí el buscador de Registrar movimiento (['productos', 'buscar', ...]). */
const CLAVE_PRODUCTOS = ['productos'] as const

export function useProductos(f: FiltrosProductos) {
  const p = new URLSearchParams({ pagina: String(f.pagina), tamano: String(f.tamano) })
  if (f.q) p.set('q', f.q)
  if (f.categoria) p.set('categoria', f.categoria)
  if (f.activo) p.set('activo', f.activo)
  return useQuery({
    queryKey: [...CLAVE_PRODUCTOS, 'lista', f],
    queryFn: ({ signal }) => apiFetch<Pagina<Producto>>(`/productos?${p.toString()}`, { signal }),
    placeholderData: keepPreviousData,
  })
}

export function useCategorias() {
  return useQuery({
    queryKey: [...CLAVE_PRODUCTOS, 'categorias'],
    queryFn: () => apiFetch<string[]>('/productos/categorias'),
  })
}

/** Nombre, mínimo, peso y medidas se ven en stock, alertas y ocupación: también se refrescan. */
function useInvalidarProductos() {
  const qc = useQueryClient()
  const invalidarStock = useInvalidarStock()
  return () => Promise.all([qc.invalidateQueries({ queryKey: CLAVE_PRODUCTOS }), invalidarStock()])
}

export function useCrearProducto() {
  const invalidar = useInvalidarProductos()
  return useMutation({
    mutationFn: (datos: ProductoNuevo) => apiFetch<Producto>('/productos', { method: 'POST', body: JSON.stringify(datos) }),
    onSuccess: () => invalidar(),
  })
}

export function useActualizarProducto() {
  const invalidar = useInvalidarProductos()
  return useMutation({
    mutationFn: ({ id, cambios }: { id: number; cambios: Partial<ProductoDatos> & { activo?: boolean } }) =>
      apiFetch<Producto>(`/productos/${id}`, { method: 'PATCH', body: JSON.stringify(cambios) }),
    onSuccess: () => invalidar(),
  })
}
