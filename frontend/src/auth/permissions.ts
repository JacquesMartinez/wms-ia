import type { Rol } from '../api/tipos'

// Refleja la matriz de specs/api.md y business-rules.md.
export type Permiso = 'usuarios' | 'movimientos' | 'revision3d' | 'almacen3d' | 'disponibilidad' | 'historial' | 'corregir' | 'reportes' | 'productos' | 'ubicaciones'

const MATRIZ: Record<Permiso, readonly Rol[]> = {
  usuarios: ['admin'],
  // RN-09: solo el admin propone, revisa y publica el layout 3D.
  revision3d: ['admin'],
  // Ver el almacén 3D (solo lectura): los cuatro roles (AC-50).
  almacen3d: ['admin', 'supervisor', 'operario', 'consulta'],
  // RN-08: consulta no escribe; registrar movimientos es de admin, supervisor y operario.
  movimientos: ['admin', 'supervisor', 'operario'],
  // Disponibilidad (AC-23, AC-29) e historial (AC-22, solo lectura): los cuatro roles.
  disponibilidad: ['admin', 'supervisor', 'operario', 'consulta'],
  historial: ['admin', 'supervisor', 'operario', 'consulta'],
  // RN-12 / AC-21: solo el supervisor o el admin corrigen un movimiento (el operario y consulta reciben 403).
  corregir: ['admin', 'supervisor'],
  // Reportes: admin, supervisor y consulta; el operario no (GET /reportes/* -> 403).
  reportes: ['admin', 'supervisor', 'consulta'],
  // AC-11: registrar y editar productos es de admin y supervisor; los demás consultan en Disponibilidad.
  productos: ['admin', 'supervisor'],
  // AC-09: solo el admin define zonas, pasillos, estantes y niveles.
  ubicaciones: ['admin'],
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
