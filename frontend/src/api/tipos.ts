export type Rol = 'admin' | 'supervisor' | 'operario' | 'consulta'

export interface Usuario {
  id: number
  username: string
  nombre: string
  rol: Rol
  activo: boolean
  creado_en: string
}

export interface Pagina<T> {
  items: T[]
  total: number
  pagina: number
  tamano: number
}
