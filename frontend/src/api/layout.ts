import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, apiFetch } from './cliente'
import type { Layout } from '../almacen3d/types'
import type { Pagina } from './tipos'

export type OrigenLayout = 'ia' | 'determinista' | 'manual'
export type EstadoLayout = 'borrador' | 'publicado' | 'archivado'

export interface ProblemaLayout {
  codigo: string
  mensaje: string
  nivel_id: number | null
  estante_id: number | null
  pasillo_id: number | null
  zona_id: number | null
}

/** Documento del layout con todos sus elementos tipados (ver src/almacen3d/types.ts). */
export type LayoutJson = Layout

export interface LayoutOut {
  id: number
  version: number
  estado: EstadoLayout
  layout: LayoutJson
  valido: boolean
  errores: ProblemaLayout[]
  advertencias: ProblemaLayout[]
  origen: OrigenLayout
  creado_en: string
  publicado_en: string | null
}

export interface LayoutPublicado {
  publicado: boolean
  layout: LayoutOut | null
  mensaje: string | null
}

export interface LayoutResumen {
  id: number
  version: number
  estado: string
  origen: string
  creado_en: string
  publicado_en: string | null
}

export interface Sincronizacion {
  publicado: boolean
  desactualizado: boolean
  niveles_faltantes: number[]
  niveles_sobrantes: number[]
  estructura_cambiada: boolean
  mensaje: string | null
}

/** Errores RN-10 del 422 al publicar: `{detail: {mensaje, errores}}`. Vacío en cualquier otro caso. */
export function problemasDe(e: unknown): ProblemaLayout[] {
  if (!(e instanceof ApiError)) return []
  const cuerpo = e.cuerpo as { detail?: { errores?: ProblemaLayout[] } } | null
  return Array.isArray(cuerpo?.detail?.errores) ? cuerpo.detail.errores : []
}

/** Toda mutación del layout invalida esta raíz (publicado, borrador, sincronización y versiones). */
export const CLAVE_LAYOUT = ['layout'] as const

export function usePublicado() {
  return useQuery({ queryKey: [...CLAVE_LAYOUT, 'publicado'], queryFn: () => apiFetch<LayoutPublicado>('/almacen/layout') })
}

/** Devuelve null cuando no hay borrador (404). */
export function useBorrador() {
  return useQuery({
    queryKey: [...CLAVE_LAYOUT, 'borrador'],
    queryFn: async () => {
      try {
        return await apiFetch<LayoutOut>('/almacen/layout/borrador')
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null
        throw e
      }
    },
  })
}

/** Solo el admin puede pedirla (a los demás roles el backend responde 403): pasar `habilitado = false`. */
export function useSincronizacion(habilitado = true) {
  return useQuery({
    queryKey: [...CLAVE_LAYOUT, 'sincronizacion'],
    queryFn: () => apiFetch<Sincronizacion>('/almacen/layout/sincronizacion'),
    enabled: habilitado,
  })
}

export function useVersiones(pagina: number, tamano = 10) {
  return useQuery({
    queryKey: [...CLAVE_LAYOUT, 'versiones', pagina, tamano],
    queryFn: () => apiFetch<Pagina<LayoutResumen>>(`/almacen/layout/versiones?pagina=${pagina}&tamano=${tamano}`),
  })
}

export function useVersion(id: number | null) {
  return useQuery({
    queryKey: [...CLAVE_LAYOUT, 'version', id],
    queryFn: () => apiFetch<LayoutOut>(`/almacen/layout/${id}`),
    enabled: id !== null,
  })
}

function useMutacionLayout<T, V>(fn: (v: V) => Promise<T>) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSettled: () => qc.invalidateQueries({ queryKey: CLAVE_LAYOUT }) })
}

export function useProponerLayout() {
  return useMutacionLayout((instrucciones: string) =>
    apiFetch<LayoutOut>('/almacen/layout/propuesta', {
      method: 'POST',
      body: JSON.stringify(instrucciones.trim() ? { instrucciones: instrucciones.trim() } : {}),
    }),
  )
}

export function usePublicarBorrador() {
  return useMutacionLayout(() => apiFetch<LayoutOut>('/almacen/layout/borrador/publicar', { method: 'POST' }))
}

export function useDescartarBorrador() {
  return useMutacionLayout(() => apiFetch<void>('/almacen/layout/borrador', { method: 'DELETE' }))
}
