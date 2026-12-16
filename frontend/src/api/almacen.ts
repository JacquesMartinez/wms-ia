// Consultas del almacén 3D: estado de ocupación, detalle de un nivel y códigos para las etiquetas.
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo } from 'react'
import type { EstadoAlmacen, Etiquetas } from '../almacen3d/types'
import { apiFetch } from './cliente'
import type { MovimientoReciente, ColorOcupacion } from './dashboard'
import { CLAVE_LAYOUT } from './layout'

export type { EstadoAlmacen, EstadoNivel } from '../almacen3d/types'

/** Raíz de la query de ocupación: los eventos SSE `inventario` la invalidan. */
export const CLAVE_ESTADO = ['almacen-estado'] as const
export const CLAVE_NIVEL = ['almacen-nivel'] as const

/** Intervalo de respaldo (P-21): solo mientras el SSE no esté conectado. */
export const INTERVALO_RESPALDO_MS = 3000

/**
 * Ocupación por nivel. `conectado` = el SSE está activo: con SSE no hay polling (AC-63);
 * con SSE caído se consulta cada 3 s (AC-81). Es la única query del 3D con `refetchInterval`.
 */
export function useEstadoAlmacen(conectado: boolean, habilitado = true) {
  const qc = useQueryClient()
  const q = useQuery({
    queryKey: CLAVE_ESTADO,
    queryFn: () => apiFetch<EstadoAlmacen>('/almacen/estado'),
    refetchInterval: conectado ? false : INTERVALO_RESPALDO_MS,
    enabled: habilitado,
  })
  // Sin SSE nadie avisa de qué niveles cambiaron: el detalle del panel se refresca con cada sondeo.
  useEffect(() => {
    if (!conectado && q.dataUpdatedAt > 0) void qc.invalidateQueries({ queryKey: CLAVE_NIVEL })
  }, [qc, conectado, q.dataUpdatedAt])
  return q
}

// --- GET /ubicaciones/niveles/{id} (backend/app/schemas/ubicaciones.py: NivelDetalle) ---
export interface NivelDetalle {
  nivel: {
    id: number
    estante_id: number
    numero: number
    alto_m: number
    capacidad_kg: number
    capacidad_m3: number
    activo: boolean
    ruta: string
  }
  contenido: { producto: { id: number; sku: string; nombre: string }; cantidad: number }[]
  carga_kg: number
  carga_m3: number
  ocupacion_pct: number
  color: ColorOcupacion
  ultimos_movimientos: MovimientoReciente[]
}

export function useNivelDetalle(id: number | null) {
  return useQuery({
    queryKey: [...CLAVE_NIVEL, id],
    queryFn: () => apiFetch<NivelDetalle>(`/ubicaciones/niveles/${id}`),
    enabled: id !== null,
  })
}

// --- GET /ubicaciones/arbol: solo para los códigos de pasillo y estante de las etiquetas ---
interface ZonaArbol {
  pasillos: { id: number; codigo: string; estantes: { id: number; codigo: string }[] }[]
}

/** Códigos registrados (P1, E3...). Si falla, el visor usa los ids: las etiquetas no son críticas. */
export function useEtiquetas(): Etiquetas | undefined {
  const q = useQuery({
    queryKey: ['almacen-etiquetas'],
    queryFn: () => apiFetch<ZonaArbol[]>('/ubicaciones/arbol'),
    staleTime: 5 * 60_000,
  })
  return useMemo(() => {
    if (!q.data) return undefined
    const e: Etiquetas = { pasillos: {}, estantes: {} }
    for (const z of q.data) {
      for (const p of z.pasillos) {
        e.pasillos[p.id] = p.codigo
        for (const es of p.estantes) e.estantes[es.id] = es.codigo
      }
    }
    return e
  }, [q.data])
}

/**
 * Si el estado (o el evento) indica otra versión de layout que la dibujada, recarga el publicado
 * (AC-75/AC-76). Con la misma versión no hace nada: la escena no se reconstruye.
 */
export function useSincronizarVersionLayout(dibujada: number | null, vigente: number | null | undefined): void {
  const qc = useQueryClient()
  useEffect(() => {
    if (dibujada === null || vigente === null || vigente === undefined || vigente === dibujada) return
    if (vigente > dibujada) void qc.invalidateQueries({ queryKey: [...CLAVE_LAYOUT, 'publicado'] })
    else void qc.invalidateQueries({ queryKey: CLAVE_ESTADO })
  }, [qc, dibujada, vigente])
}
