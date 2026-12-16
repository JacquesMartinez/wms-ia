import { PackageCheck } from 'lucide-react'
import { useState } from 'react'
import { useReporte, type ReporteDisponibilidad, type ReporteReposicion, type TipoReporte } from '../api/reportes'
import { mensajeError } from '../components/comun/mensajes'
import { Descargas } from '../components/reportes/Descargas'
import { PreviaDisponibilidad, PreviaReposicion } from '../components/reportes/Previas'
import { fechaLegible } from '../components/historial/utils'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando, Vacio } from '../components/ui/Estados'

const PESTANAS: { tipo: TipoReporte; etiqueta: string }[] = [
  { tipo: 'disponibilidad', etiqueta: 'Disponibilidad' },
  { tipo: 'reposicion', etiqueta: 'Reposición' },
]

function Disponibilidad() {
  const q = useReporte<ReporteDisponibilidad>('disponibilidad')
  if (q.isPending) return <Cargando>Generando reporte…</Cargando>
  if (q.isError) return <Aviso tono="error" rol="alert">{mensajeError(q.error)}</Aviso>
  return (
    <div className="space-y-3">
      <p className="text-sm text-tinta-tenue">Generado: {fechaLegible(q.data.generado_en)}</p>
      {q.data.filas.length === 0 ? <Vacio Icono={PackageCheck}>No hay productos para mostrar.</Vacio> : <PreviaDisponibilidad datos={q.data} />}
    </div>
  )
}

function Reposicion() {
  const q = useReporte<ReporteReposicion>('reposicion')
  if (q.isPending) return <Cargando>Generando reporte…</Cargando>
  if (q.isError) return <Aviso tono="error" rol="alert">{mensajeError(q.error)}</Aviso>
  return (
    <div className="space-y-3">
      <p className="text-sm text-tinta-tenue">Generado: {fechaLegible(q.data.generado_en)}</p>
      {q.data.filas.length === 0 ? <Vacio Icono={PackageCheck}>{q.data.mensaje ?? 'No hay productos para reponer'}</Vacio> : <PreviaReposicion datos={q.data} />}
    </div>
  )
}

/** Reportes (AC-30, AC-31, AC-32): admin, supervisor y consulta. Solo lectura. */
export function ReportesPage() {
  const [tipo, setTipo] = useState<TipoReporte>('disponibilidad')
  return (
    <section className="space-y-6">
      <EncabezadoPagina titulo="Reportes" descripcion="Revisa la vista previa y descarga el archivo completo." />
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div role="tablist" aria-label="Tipo de reporte" className="inline-flex gap-1 rounded-control bg-linea/70 p-1">
          {PESTANAS.map((p) => (
            <button
              key={p.tipo}
              type="button"
              role="tab"
              id={`tab-${p.tipo}`}
              aria-selected={tipo === p.tipo}
              aria-controls="panel-reporte"
              onClick={() => setTipo(p.tipo)}
              className={`min-h-12 rounded-lg px-5 font-medium transition-colors ${tipo === p.tipo ? 'bg-white text-tinta shadow-panel' : 'text-tinta-suave hover:text-tinta'}`}
            >
              {p.etiqueta}
            </button>
          ))}
        </div>
        <Descargas key={tipo} tipo={tipo} />
      </div>
      <div role="tabpanel" id="panel-reporte" aria-labelledby={`tab-${tipo}`} className="space-y-4">
        {tipo === 'disponibilidad' ? <Disponibilidad /> : <Reposicion />}
      </div>
    </section>
  )
}
