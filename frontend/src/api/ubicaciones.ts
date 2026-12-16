// Estructura del almacén: medidas y jerarquía zona > pasillo > estante > nivel (HU-02). Solo el admin escribe.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, apiFetch } from './cliente'
import type { ColorOcupacion } from './dashboard'
import { CLAVE_LAYOUT } from './layout'
import { useInvalidarStock } from './movimientos'

export interface Almacen {
  nombre: string
  largo_m: number
  ancho_m: number
  alto_m: number
  entrada: { x: number; z: number }
}

export interface Nivel {
  id: number
  estante_id: number
  numero: number
  alto_m: number
  capacidad_kg: number
  capacidad_m3: number
  activo: boolean
  ruta: string
  carga_kg: number
  carga_m3: number
  ocupacion_pct: number
  color: ColorOcupacion
}

export interface Estante {
  id: number
  pasillo_id: number
  codigo: string
  largo_m: number
  fondo_m: number
  alto_m: number
  niveles: Nivel[]
}

export interface Pasillo {
  id: number
  zona_id: number
  codigo: string
  ancho_m: number
  estantes: Estante[]
}

export interface Zona {
  id: number
  codigo: string
  nombre: string
  descripcion: string | null
  pasillos: Pasillo[]
}

/** Cuerpo de crear y editar por recurso. Al editar, el backend ignora los campos que no admite cambiar. */
interface DatosPorRecurso {
  zonas: { codigo: string; nombre: string; descripcion: string | null }
  pasillos: { zona_id?: number; codigo: string; ancho_m: number }
  estantes: { pasillo_id?: number; codigo: string; largo_m: number; fondo_m: number; alto_m: number }
  niveles: { estante_id?: number; numero?: number; alto_m: number; capacidad_kg: number; capacidad_m3: number; activo?: boolean }
}
export type Recurso = keyof DatosPorRecurso

const CLAVE_UBICACIONES = ['ubicaciones'] as const
const CLAVE_ALMACEN = ['almacen-datos'] as const

export function useArbol() {
  return useQuery({ queryKey: [...CLAVE_UBICACIONES, 'arbol'], queryFn: () => apiFetch<Zona[]>('/ubicaciones/arbol') })
}

/** Devuelve null si el almacén aún no está configurado (404). */
export function useAlmacen() {
  return useQuery({
    queryKey: CLAVE_ALMACEN,
    queryFn: async () => {
      try {
        return await apiFetch<Almacen>('/almacen')
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null
        throw e
      }
    },
  })
}

/** Cambiar la estructura toca la ocupación, las etiquetas del 3D y si el layout sigue al día (AC-55). */
function useInvalidarEstructura() {
  const qc = useQueryClient()
  const invalidarStock = useInvalidarStock()
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: CLAVE_UBICACIONES }),
      qc.invalidateQueries({ queryKey: CLAVE_ALMACEN }),
      qc.invalidateQueries({ queryKey: ['almacen-etiquetas'] }),
      qc.invalidateQueries({ queryKey: CLAVE_LAYOUT }),
      invalidarStock(),
    ])
}

export function useGuardarAlmacen() {
  const invalidar = useInvalidarEstructura()
  return useMutation({
    mutationFn: (datos: Almacen) => apiFetch<Almacen>('/almacen', { method: 'PUT', body: JSON.stringify(datos) }),
    onSuccess: () => invalidar(),
  })
}

/** Con `id` edita; sin `id` crea. */
export function useGuardarUbicacion<R extends Recurso>(recurso: R) {
  const invalidar = useInvalidarEstructura()
  return useMutation({
    mutationFn: ({ id, datos }: { id?: number; datos: DatosPorRecurso[R] }) =>
      apiFetch<{ id: number }>(`/ubicaciones/${recurso}${id === undefined ? '' : `/${id}`}`, {
        method: id === undefined ? 'POST' : 'PATCH',
        body: JSON.stringify(datos),
      }),
    onSuccess: () => invalidar(),
  })
}

export function useEliminarUbicacion() {
  const invalidar = useInvalidarEstructura()
  return useMutation({
    mutationFn: ({ recurso, id }: { recurso: Recurso; id: number }) => apiFetch<void>(`/ubicaciones/${recurso}/${id}`, { method: 'DELETE' }),
    onSuccess: () => invalidar(),
  })
}
