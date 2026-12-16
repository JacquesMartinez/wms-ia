import type { Rol } from '../api/tipos'

// Refleja la matriz de specs/api.md y business-rules.md.
export type Permiso = 'usuarios' | 'movimientos' | 'revision3d' | 'almacen3d'

const MATRIZ: Record<Permiso, readonly Rol[]> = {
  usuarios: ['admin'],
  // RN-09: solo el admin propone, revisa y publica el layout 3D.
  revision3d: ['admin'],
  // Ver el almacén 3D (solo lectura): los cuatro roles (AC-50).
  almacen3d: ['admin', 'supervisor', 'operario', 'consulta'],
  // RN-08: consulta no escribe; registrar movimientos es de admin, supervisor y operario.
  movimientos: ['admin', 'supervisor', 'operario'],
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
