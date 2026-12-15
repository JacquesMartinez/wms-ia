// Cliente HTTP único del frontend. Todas las llamadas a /api/v1 pasan por aquí.
const BASE_URL = `${import.meta.env.VITE_API_URL ?? ''}/api/v1`

export const CLAVE_TOKEN = 'wms_token'
export const CLAVE_USUARIO = 'wms_usuario'
export const EVENTO_SESION_EXPIRADA = 'wms:sesion-expirada'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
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
    const detalle =
      cuerpo && typeof cuerpo === 'object' && 'detail' in cuerpo && typeof cuerpo.detail === 'string'
        ? cuerpo.detail
        : `Error ${respuesta.status}`
    throw new ApiError(respuesta.status, detalle)
  }
  if (respuesta.status === 204) return undefined as T
  return (await respuesta.json()) as T
}
