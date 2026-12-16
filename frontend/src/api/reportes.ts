// Reportes (AC-30, AC-31, AC-32): vista previa JSON y descarga con token (fetch + blob).
import { useQuery } from '@tanstack/react-query'
import { apiFetch, ApiError, BASE_URL, CLAVE_TOKEN, EVENTO_SESION_EXPIRADA, extraerDetalle } from './cliente'

export type TipoReporte = 'disponibilidad' | 'reposicion'
export type FormatoArchivo = 'csv' | 'xlsx' | 'pdf'

export interface ReporteDisponibilidad {
  generado_en: string
  filas: {
    sku: string
    nombre: string
    categoria: string
    unidad_medida: string
    ubicaciones: { ruta: string; cantidad: number }[]
    total: number
  }[]
}

export interface ReporteReposicion {
  generado_en: string
  factor: number
  filas: { sku: string; nombre: string; stock_total: number; stock_minimo: number; cantidad_sugerida: number }[]
  mensaje?: string | null
}

export function useReporte<T extends ReporteDisponibilidad | ReporteReposicion>(tipo: TipoReporte) {
  return useQuery({
    queryKey: ['reportes', tipo],
    queryFn: () => apiFetch<T>(`/reportes/${tipo}?formato=json`),
    // El reporte es una foto del momento: se vuelve a pedir cada vez que se abre.
    refetchOnMount: 'always',
  })
}

/** Nombre de `Content-Disposition: attachment; filename="x.csv"`; null si no viene. */
export function nombreDeArchivo(cabecera: string | null): string | null {
  if (!cabecera) return null
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cabecera)
  return m ? decodeURIComponent(m[1].trim()) : null
}

/** Descarga con Authorization (un enlace simple no puede llevar el token) y devuelve el archivo. */
export async function descargarReporte(tipo: TipoReporte, formato: FormatoArchivo): Promise<{ blob: Blob; nombre: string }> {
  const token = localStorage.getItem(CLAVE_TOKEN)
  const headers = new Headers()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const r = await fetch(`${BASE_URL}/reportes/${tipo}?formato=${formato}`, { headers })
  if (!r.ok) {
    if (r.status === 401 && token) window.dispatchEvent(new Event(EVENTO_SESION_EXPIRADA))
    const cuerpo: unknown = await r.json().catch(() => null)
    throw new ApiError(r.status, extraerDetalle(cuerpo, r.status), cuerpo)
  }
  const nombre = nombreDeArchivo(r.headers.get('Content-Disposition')) ?? `${tipo}.${formato}`
  return { blob: await r.blob(), nombre }
}

/** Dispara el guardado del archivo en el navegador. */
export function guardarArchivo(blob: Blob, nombre: string): void {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = nombre
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}
