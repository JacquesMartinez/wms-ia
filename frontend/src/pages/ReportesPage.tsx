import { useState } from 'react'
import { useReporte, type ReporteDisponibilidad, type ReporteReposicion, type TipoReporte } from '../api/reportes'
import { mensajeError } from '../components/comun/mensajes'
import { Descargas } from '../components/reportes/Descargas'
import { PreviaDisponibilidad, PreviaReposicion } from '../components/reportes/Previas'
import { fechaLegible } from '../components/historial/utils'

const PESTANAS: { tipo: TipoReporte; etiqueta: string }[] = [
  { tipo: 'disponibilidad', etiqueta: 'Disponibilidad' },
  { tipo: 'reposicion', etiqueta: 'Reposición' },
]

function Disponibilidad() {
  const q = useReporte<ReporteDisponibilidad>('disponibilidad')
  if (q.isPending) return <p role="status" aria-busy="true" className="text-slate-500">Generando reporte…</p>
  if (q.isError) return <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">{mensajeError(q.error)}</p>
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-500">Generado: {fechaLegible(q.data.generado_en)}</p>
      {q.data.filas.length === 0 ? <p className="text-slate-600">No hay productos para mostrar.</p> : <PreviaDisponibilidad datos={q.data} />}
    </div>
  )
}

function Reposicion() {
  const q = useReporte<ReporteReposicion>('reposicion')
  if (q.isPending) return <p role="status" aria-busy="true" className="text-slate-500">Generando reporte…</p>
  if (q.isError) return <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">{mensajeError(q.error)}</p>
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-500">Generado: {fechaLegible(q.data.generado_en)}</p>
      {q.data.filas.length === 0 ? <p className="text-slate-600">{q.data.mensaje ?? 'No hay productos para reponer'}</p> : <PreviaReposicion datos={q.data} />}
    </div>
  )
}

/** Reportes (AC-30, AC-31, AC-32): admin, supervisor y consulta. Solo lectura. */
export function ReportesPage() {
  const [tipo, setTipo] = useState<TipoReporte>('disponibilidad')
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Reportes</h2>
      <div role="tablist" aria-label="Tipo de reporte" className="flex gap-2">
        {PESTANAS.map((p) => (
          <button
            key={p.tipo}
            type="button"
            role="tab"
            id={`tab-${p.tipo}`}
            aria-selected={tipo === p.tipo}
            aria-controls="panel-reporte"
            onClick={() => setTipo(p.tipo)}
            className={`min-h-12 rounded-lg px-5 font-medium ${tipo === p.tipo ? 'bg-blue-700 text-white' : 'border border-slate-300 bg-white'}`}
          >
            {p.etiqueta}
          </button>
        ))}
      </div>
      <div role="tabpanel" id="panel-reporte" aria-labelledby={`tab-${tipo}`} className="space-y-4">
        <Descargas key={tipo} tipo={tipo} />
        {tipo === 'disponibilidad' ? <Disponibilidad /> : <Reposicion />}
      </div>
    </section>
  )
}
