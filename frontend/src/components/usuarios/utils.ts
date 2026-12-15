import { ApiError } from '../../api/cliente'
import type { Rol } from '../../api/tipos'

export const ROLES: Rol[] = ['admin', 'supervisor', 'operario', 'consulta']

export function mensajeError(err: unknown): string {
  return err instanceof ApiError ? err.message : 'No se pudo conectar con el servidor'
}
