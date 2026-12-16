import {
  Box, ChartColumn, History, LayoutDashboard, PackagePlus, PackageSearch, Sparkles, SquarePen, Tags, Users, Warehouse, type LucideIcon,
} from 'lucide-react'
import type { Rol } from '../../api/tipos'
import { puede, type Permiso } from '../../auth/permissions'

export interface EntradaMenu {
  ruta: string
  texto: string
  Icono: LucideIcon
  /** Sin permiso declarado la ven los cuatro roles. */
  permiso?: Permiso
}

export interface GrupoMenu {
  titulo: string
  entradas: EntradaMenu[]
}

const MENU: GrupoMenu[] = [
  {
    titulo: 'Inventario',
    entradas: [
      { ruta: '/', texto: 'Dashboard', Icono: LayoutDashboard },
      { ruta: '/disponibilidad', texto: 'Disponibilidad', Icono: PackageSearch, permiso: 'disponibilidad' },
      { ruta: '/almacen/3d', texto: 'Almacén 3D', Icono: Box, permiso: 'almacen3d' },
    ],
  },
  {
    titulo: 'Movimientos',
    entradas: [
      { ruta: '/movimientos/nuevo', texto: 'Registrar movimiento', Icono: PackagePlus, permiso: 'movimientos' },
      { ruta: '/historial', texto: 'Historial', Icono: History, permiso: 'historial' },
    ],
  },
  {
    titulo: 'Catálogo',
    entradas: [
      { ruta: '/productos', texto: 'Productos', Icono: Tags, permiso: 'productos' },
      { ruta: '/ubicaciones', texto: 'Ubicaciones', Icono: Warehouse, permiso: 'ubicaciones' },
    ],
  },
  {
    titulo: 'Análisis',
    entradas: [
      { ruta: '/asistente', texto: 'Asistente IA', Icono: Sparkles },
      { ruta: '/reportes', texto: 'Reportes', Icono: ChartColumn, permiso: 'reportes' },
    ],
  },
  {
    titulo: 'Administración',
    entradas: [
      { ruta: '/almacen/revision', texto: 'Revisión del modelo 3D', Icono: SquarePen, permiso: 'revision3d' },
      { ruta: '/usuarios', texto: 'Usuarios', Icono: Users, permiso: 'usuarios' },
    ],
  },
]

/** Menú del rol: sin las entradas que no puede abrir y sin grupos vacíos. */
export function menuDe(rol: Rol | undefined): GrupoMenu[] {
  return MENU.map((g) => ({ ...g, entradas: g.entradas.filter((e) => !e.permiso || puede(rol, e.permiso)) })).filter((g) => g.entradas.length > 0)
}
