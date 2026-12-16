import { useDashboard } from '../api/dashboard'
import { GraficoZonas } from '../components/dashboard/GraficoZonas'
import { TablaAlertas, TablaMovimientos } from '../components/dashboard/Tablas'
import { Tarjetas } from '../components/dashboard/Tarjetas'
import { fechaLegible } from '../components/historial/utils'
import { ApiError } from '../api/cliente'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando } from '../components/ui/Estados'
import { botonSecundario } from '../components/ui/estilos'

export function DashboardPage() {
  const { data, isPending, isError, error, refetch, isFetching } = useDashboard()

  if (isPending) return <Cargando>Cargando dashboard...</Cargando>
  if (isError) {
    return (
      <Aviso tono="error" rol="alert" accion={<button type="button" onClick={() => void refetch()} className={botonSecundario}>Reintentar</button>}>
        {error instanceof ApiError ? error.message : 'No se pudo cargar el dashboard.'}
      </Aviso>
    )
  }
  const vacio = data.ocupacion_por_zona.length === 0 && data.movimientos_recientes.length === 0 && data.ocupacion_general.capacidad_kg === 0
  return (
    <div className="space-y-6">
      <EncabezadoPagina
        titulo="Dashboard"
        descripcion="El estado del almacén de un vistazo."
        acciones={<p className="text-sm text-tinta-tenue" aria-busy={isFetching}>Actualizado: {fechaLegible(data.generado_en)}</p>}
      />
      {vacio && <Aviso tono="info">El almacén aún no tiene ubicaciones ni movimientos.</Aviso>}
      <Tarjetas d={data} />
      <div className="grid gap-4 *:min-w-0 xl:grid-cols-2">
        <GraficoZonas zonas={data.ocupacion_por_zona} />
        <TablaAlertas alertas={data.bajo_minimo} />
      </div>
      <TablaMovimientos movimientos={data.movimientos_recientes} />
    </div>
  )
}
