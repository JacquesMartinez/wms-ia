import { useDashboard } from '../api/dashboard'
import { GraficoZonas } from '../components/dashboard/GraficoZonas'
import { TablaAlertas, TablaMovimientos } from '../components/dashboard/Tablas'
import { Tarjetas } from '../components/dashboard/Tarjetas'
import { fechaLocal } from '../components/dashboard/utils'
import { ApiError } from '../api/cliente'

export function DashboardPage() {
  const { data, isPending, isError, error, refetch, isFetching } = useDashboard()

  if (isPending) {
    return (
      <p role="status" aria-busy="true" className="text-slate-500">
        Cargando dashboard...
      </p>
    )
  }
  if (isError) {
    return (
      <div role="alert" className="space-y-3 rounded-xl border border-red-300 bg-red-50 p-4 text-red-800">
        <p>{error instanceof ApiError ? error.message : 'No se pudo cargar el dashboard.'}</p>
        <button type="button" onClick={() => void refetch()} className="min-h-12 rounded-lg border border-red-400 px-4 font-medium">
          Reintentar
        </button>
      </div>
    )
  }
  const vacio = data.ocupacion_por_zona.length === 0 && data.movimientos_recientes.length === 0 && data.ocupacion_general.capacidad_kg === 0
  return (
    <div className="space-y-4">
      <div className="flex items-baseline justify-between">
        <h2 className="text-xl font-semibold">Dashboard</h2>
        <p className="text-xs text-slate-500" aria-busy={isFetching}>
          Actualizado: {fechaLocal(data.generado_en)}
        </p>
      </div>
      {vacio && <p className="text-slate-500">El almacén aún no tiene ubicaciones ni movimientos.</p>}
      <Tarjetas d={data} />
      <GraficoZonas zonas={data.ocupacion_por_zona} />
      <TablaAlertas alertas={data.bajo_minimo} />
      <TablaMovimientos movimientos={data.movimientos_recientes} />
    </div>
  )
}
