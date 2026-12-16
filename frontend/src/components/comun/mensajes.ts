import { ApiError } from '../../api/cliente'

/** Texto en español para cualquier error de la API; el 403 nunca llega como pantalla rota (DIR-18). */
export function mensajeError(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 403) return 'No tienes permiso para realizar esta acción.'
    return e.message
  }
  return 'No se pudo contactar con el servidor.'
}
