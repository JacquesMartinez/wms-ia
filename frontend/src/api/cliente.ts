// Cliente HTTP único del frontend. Todas las llamadas a /api/v1 pasan por aquí.
export const BASE_URL = `${import.meta.env.VITE_API_URL ?? ''}/api/v1`

export const CLAVE_TOKEN = 'wms_token'
export const CLAVE_USUARIO = 'wms_usuario'
export const EVENTO_SESION_EXPIRADA = 'wms:sesion-expirada'

export class ApiError extends Error {
  readonly status: number
  /** Cuerpo JSON del error, para quien necesite más que el mensaje. */
  readonly cuerpo: unknown

  constructor(status: number, message: string, cuerpo: unknown = null) {
    super(message)
    this.status = status
    this.cuerpo = cuerpo
  }
}

const CAMPOS: Record<string, string> = {
  username: 'Usuario',
  nombre: 'Nombre',
  password: 'Contraseña',
  rol: 'Rol',
  activo: 'Estado',
  sku: 'SKU',
  categoria: 'Categoría',
  unidad_medida: 'Unidad',
  largo_m: 'Largo',
  ancho_m: 'Ancho',
  fondo_m: 'Fondo',
  alto_m: 'Alto',
  peso_kg: 'Peso',
  stock_minimo: 'Stock mínimo',
  codigo: 'Código',
  numero: 'Número',
  capacidad_kg: 'Capacidad en kg',
  capacidad_m3: 'Capacidad en m³',
}

interface ErrorCampo {
  campo?: string
  mensaje?: string
}

function describir(e: ErrorCampo): string {
  const nombre = e.campo ? (CAMPOS[e.campo] ?? e.campo) : null
  const motivo = e.mensaje ?? 'valor no válido'
  return nombre ? `${nombre}: ${motivo}` : motivo
}

/** Convierte el cuerpo de error ({detail, errores?: [{campo, mensaje}]}) en un mensaje legible. */
export function extraerDetalle(cuerpo: unknown, status: number): string {
  if (cuerpo && typeof cuerpo === 'object') {
    if ('errores' in cuerpo && Array.isArray(cuerpo.errores) && cuerpo.errores.length > 0) {
      return cuerpo.errores.map((e) => describir(e as ErrorCampo)).join('. ')
    }
    if ('detail' in cuerpo && typeof cuerpo.detail === 'string') return cuerpo.detail
    // Publicar un layout inválido: detail = {mensaje, errores: [...]}.
    if ('detail' in cuerpo && cuerpo.detail && typeof cuerpo.detail === 'object' && 'mensaje' in cuerpo.detail && typeof cuerpo.detail.mensaje === 'string') {
      return cuerpo.detail.mensaje
    }
  }
  return `Error ${status}`
}

export async function apiFetch<T>(ruta: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const token = localStorage.getItem(CLAVE_TOKEN)
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const respuesta = await fetch(`${BASE_URL}${ruta}`, { ...init, headers })
  if (!respuesta.ok) {
    // 401 fuera del login: la sesión caducó; el AuthProvider cierra sesión.
    if (respuesta.status === 401 && token && ruta !== '/auth/login') {
      window.dispatchEvent(new Event(EVENTO_SESION_EXPIRADA))
    }
    const cuerpo: unknown = await respuesta.json().catch(() => null)
    const detalle = extraerDetalle(cuerpo, respuesta.status)
    throw new ApiError(respuesta.status, detalle, cuerpo)
  }
  if (respuesta.status === 204) return undefined as T
  return (await respuesta.json()) as T
}
