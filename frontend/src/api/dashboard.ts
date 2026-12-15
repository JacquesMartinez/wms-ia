import { useQuery } from '@tanstack/react-query'
import { apiFetch } from './cliente'

export type ColorOcupacion = 'verde' | 'amarillo' | 'rojo'
export type TipoMovimiento = 'ENTRADA' | 'SALIDA' | 'TRASLADO' | 'AJUSTE'

export interface Ocupacion {
  carga_kg: number
  capacidad_kg: number
  pct_kg: number
  carga_m3: number
  capacidad_m3: number
  pct_m3: number
  pct: number
  color: ColorOcupacion
}

export interface OcupacionZona extends Ocupacion {
  zona: { id: number; codigo: string; nombre: string }
}

export interface Alerta {
  producto: { id: number; sku: string; nombre: string }
  stock_total: number
  stock_minimo: number
  faltante: number
}

export interface MovimientoReciente {
  id: number
  tipo: TipoMovimiento
  producto: { id: number; sku: string; nombre: string }
  cantidad: number
  origen: { id: number; ruta: string } | null
  destino: { id: number; ruta: string } | null
  usuario: { id: number; username: string; nombre: string }
  fecha: string
}

export interface Dashboard {
  ocupacion_general: Ocupacion
  ocupacion_por_zona: OcupacionZona[]
  bajo_minimo: Alerta[]
  movimientos_recientes: MovimientoReciente[]
  movimientos_hoy: number
  generado_en: string
}

/** Clave única: quien registre un movimiento debe invalidar ['dashboard']. */
export const CLAVE_DASHBOARD = ['dashboard'] as const

export function useDashboard() {
  return useQuery({
    queryKey: CLAVE_DASHBOARD,
    queryFn: () => apiFetch<Dashboard>('/dashboard'),
    // Sin polling (specs: solo el 3D tiene respaldo); se refresca al montar y al volver el foco.
    refetchOnMount: 'always',
    refetchOnWindowFocus: true,
  })
}
