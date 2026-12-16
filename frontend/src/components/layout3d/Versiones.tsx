import { useState } from 'react'
import { useVersion, useVersiones } from '../../api/layout'
import { ApiError } from '../../api/cliente'
import { TarjetaLayout } from './TarjetaLayout'
import { ETIQUETA_ORIGEN, fecha } from './utils'

function Detalle({ id }: { id: number }) {
  const v = useVersion(id)
  if (v.isPending) return <p role="status" className="text-slate-500">Cargando versión…</p>
  if (v.isError) return <p role="alert" className="text-red-700">{v.error instanceof ApiError ? v.error.message : 'No se pudo cargar la versión.'}</p>
  return <TarjetaLayout titulo={`Detalle de la versión ${v.data.version} (${v.data.estado})`} l={v.data} />
}

export function Versiones() {
  const [pagina, setPagina] = useState(1)
  const [abierta, setAbierta] = useState<number | null>(null)
  const q = useVersiones(pagina)
  const totalPaginas = q.data ? Math.max(1, Math.ceil(q.data.total / q.data.tamano)) : 1
  return (
    <section aria-label="Versiones del layout" className="space-y-3">
      <h3 className="text-lg font-semibold">Versiones</h3>
      {q.isPending && <p role="status" className="text-slate-500">Cargando versiones…</p>}
      {q.isError && <p role="alert" className="text-red-700">No se pudieron cargar las versiones.</p>}
      {q.isSuccess && q.data.items.length === 0 && <p className="text-slate-500">Aún no hay versiones del layout.</p>}
      {q.isSuccess && q.data.items.length > 0 && (
        <ul className="space-y-2">
          {q.data.items.map((v) => (
            <li key={v.id}>
              <button
                type="button"
                onClick={() => setAbierta(v.id === abierta ? null : v.id)}
                aria-expanded={abierta === v.id}
                className="min-h-12 w-full rounded-lg border border-slate-300 bg-white px-4 text-left"
              >
                <strong>v{v.version}</strong> · {v.estado} · {ETIQUETA_ORIGEN[v.origen as keyof typeof ETIQUETA_ORIGEN] ?? v.origen} · {fecha(v.creado_en)}
              </button>
            </li>
          ))}
        </ul>
      )}
      {totalPaginas > 1 && (
        <div className="flex items-center gap-3">
          <button type="button" disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)} className="min-h-12 rounded-lg border border-slate-300 px-4 disabled:opacity-50">Anterior</button>
          <span>Página {pagina} de {totalPaginas}</span>
          <button type="button" disabled={pagina >= totalPaginas} onClick={() => setPagina(pagina + 1)} className="min-h-12 rounded-lg border border-slate-300 px-4 disabled:opacity-50">Siguiente</button>
        </div>
      )}
      {abierta !== null && <Detalle id={abierta} />}
    </section>
  )
}
