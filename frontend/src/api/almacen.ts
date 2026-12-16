// Consultas del almacén 3D: estado de ocupación, detalle de un nivel y códigos para las etiquetas.
import { useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef } from 'react'
import type { EstadoAlmacen, Etiquetas, PuntoRuta } from '../almacen3d/types'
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

// --- GET /almacen/buscar?q= (AC-44): productos con su cantidad y los niveles donde están ---
export interface NivelConStock {
  nivel_id: number
  estante_id: number
  /** Texto legible "Zona A › Pasillo 2 › Estante 3 › Nivel 1". */
  ruta: string
  cantidad: number
  /** El backend lo agrega (false = tiene stock pero el layout publicado no lo dibuja); el visor ya filtra por layout. */
  en_layout?: boolean
}

export interface ResultadoBusqueda {
  producto: { id: number; sku: string; nombre: string }
  niveles: NivelConStock[]
}

export const CLAVE_BUSQUEDA = ['almacen-buscar'] as const
/** Mínimo de caracteres para pedir la búsqueda (igual que el buscador de productos). */
export const MIN_BUSQUEDA = 2

export const totalDe = (r: ResultadoBusqueda): number => r.niveles.reduce((suma, n) => suma + n.cantidad, 0)

function opcionesBusqueda(termino: string) {
  return {
    queryKey: [...CLAVE_BUSQUEDA, termino],
    queryFn: ({ signal }: { signal: AbortSignal }) =>
      apiFetch<ResultadoBusqueda[]>(`/almacen/buscar?q=${encodeURIComponent(termino)}`, { signal }),
  }
}

/** Búsqueda inmediata (Enter): reutiliza la caché si ya hay respuesta fresca para ese término. */
export function buscarAhora(qc: QueryClient, q: string): Promise<ResultadoBusqueda[]> {
  return qc.fetchQuery({ ...opcionesBusqueda(q.trim()), staleTime: 5000 })
}

/** La clave lleva el término: una respuesta vieja nunca reemplaza a la del término actual. */
export function useBuscarEnAlmacen(q: string) {
  const termino = q.trim()
  return useQuery({ ...opcionesBusqueda(termino), enabled: termino.length >= MIN_BUSQUEDA })
}

/**
 * Producto elegido, siempre al día: cada vez que llega un estado nuevo del almacén (evento SSE, reconexión
 * o sondeo) se vuelve a pedir la búsqueda. Si el producto ya no sale, se quedó sin stock: niveles vacíos.
 */
export function useElegidoAlDia(
  elegido: { resultado: ResultadoBusqueda; termino: string } | null,
  estadoActualizadoEn: number,
): ResultadoBusqueda | null {
  const qc = useQueryClient()
  const anterior = useRef(estadoActualizadoEn)
  const q = useQuery({
    ...opcionesBusqueda(elegido?.termino ?? ''),
    enabled: elegido !== null,
    staleTime: 5000, // al elegir ya hay respuesta en caché: no se pide otra vez
  })
  useEffect(() => {
    const previo = anterior.current
    anterior.current = estadoActualizadoEn
    if (previo > 0 && estadoActualizadoEn > previo) void qc.invalidateQueries({ queryKey: CLAVE_BUSQUEDA })
  }, [qc, estadoActualizadoEn])
  return useMemo(() => {
    if (!elegido) return null
    if (!q.data) return elegido.resultado
    return q.data.find((r) => r.producto.id === elegido.resultado.producto.id) ?? { ...elegido.resultado, niveles: [] }
  }, [elegido, q.data])
}

// --- GET /almacen/ruta (AC-44, AC-67, AC-74): 200 con bandera, no errores ---
export interface Ruta {
  encontrada: boolean
  motivo: 'ok' | 'sin_camino' | 'sin_layout'
  puntos: PuntoRuta[]
  longitud_m: number | null
  mensaje: string | null
}

export const CLAVE_RUTA = ['almacen-ruta'] as const

/**
 * Ruta al nivel `nivelId` desde la entrada (`desdeNivelId` null) o desde otro nivel ("Estoy aquí").
 * La versión del layout va en la clave: si el modelo cambia, la ruta se vuelve a calcular.
 */
export function useRutaAlmacen(nivelId: number | null, desdeNivelId: number | null, version: number | null) {
  return useQuery({
    queryKey: [...CLAVE_RUTA, version, nivelId, desdeNivelId],
    queryFn: ({ signal }) => {
      const p = new URLSearchParams({ nivel_id: String(nivelId) })
      if (desdeNivelId !== null) p.set('desde_nivel_id', String(desdeNivelId))
      return apiFetch<Ruta>(`/almacen/ruta?${p.toString()}`, { signal })
    },
    enabled: nivelId !== null && version !== null,
  })
}
