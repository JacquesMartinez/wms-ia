import type { Rol } from '../api/tipos'

// Refleja la matriz de specs/api.md y business-rules.md.
export type Permiso = 'usuarios'

const MATRIZ: Record<Permiso, readonly Rol[]> = {
  usuarios: ['admin'],
}

export function puede(rol: Rol | undefined, permiso: Permiso): boolean {
  return rol !== undefined && MATRIZ[permiso].includes(rol)
}

export const ETIQUETA_ROL: Record<Rol, string> = {
  admin: 'Administrador',
  supervisor: 'Supervisor',
  operario: 'Operario',
  consulta: 'Consulta',
}
