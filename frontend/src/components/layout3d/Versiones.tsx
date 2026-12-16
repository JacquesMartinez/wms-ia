import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import { useVersion, useVersiones } from '../../api/layout'
import { ApiError } from '../../api/cliente'
import { Aviso } from '../ui/Aviso'
import { botonSecundario, panel, tituloPanel } from '../ui/estilos'
import { Cargando } from '../ui/Estados'
import { TarjetaLayout } from './TarjetaLayout'
import { ETIQUETA_ORIGEN, fecha } from './utils'

function Detalle({ id }: { id: number }) {
  const v = useVersion(id)
  if (v.isPending) return <Cargando>Cargando versión…</Cargando>
  if (v.isError) return <Aviso tono="error" rol="alert">{v.error instanceof ApiError ? v.error.message : 'No se pudo cargar la versión.'}</Aviso>
  return <TarjetaLayout titulo={`Detalle de la versión ${v.data.version} (${v.data.estado})`} l={v.data} />
}

export function Versiones() {
  const [pagina, setPagina] = useState(1)
  const [abierta, setAbierta] = useState<number | null>(null)
  const q = useVersiones(pagina)
  const totalPaginas = q.data ? Math.max(1, Math.ceil(q.data.total / q.data.tamano)) : 1
  return (
    <section aria-label="Versiones del layout" className="space-y-3">
      <h3 className={tituloPanel}>Versiones</h3>
      {q.isPending && <Cargando>Cargando versiones…</Cargando>}
      {q.isError && <Aviso tono="error" rol="alert">No se pudieron cargar las versiones.</Aviso>}
      {q.isSuccess && q.data.items.length === 0 && <p className="text-tinta-suave">Aún no hay versiones del layout.</p>}
      {q.isSuccess && q.data.items.length > 0 && (
        <ul className={`${panel} divide-y divide-linea overflow-hidden`}>
          {q.data.items.map((v) => (
            <li key={v.id}>
              <button
                type="button"
                onClick={() => setAbierta(v.id === abierta ? null : v.id)}
                aria-expanded={abierta === v.id}
                className={`flex min-h-14 w-full items-center justify-between gap-3 px-5 py-2 text-left hover:bg-lienzo ${abierta === v.id ? 'bg-marca-50' : ''}`}
              >
                <span><strong>v{v.version}</strong> · {v.estado} · {ETIQUETA_ORIGEN[v.origen as keyof typeof ETIQUETA_ORIGEN] ?? v.origen} · {fecha(v.creado_en)}</span>
                <ChevronDown aria-hidden="true" className={`size-5 shrink-0 text-tinta-tenue transition-transform ${abierta === v.id ? 'rotate-180' : ''}`} />
              </button>
            </li>
          ))}
        </ul>
      )}
      {totalPaginas > 1 && (
        <div className="flex items-center gap-3">
          <button type="button" disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)} className={botonSecundario}>Anterior</button>
          <span>Página {pagina} de {totalPaginas}</span>
          <button type="button" disabled={pagina >= totalPaginas} onClick={() => setPagina(pagina + 1)} className={botonSecundario}>Siguiente</button>
        </div>
      )}
      {abierta !== null && <Detalle id={abierta} />}
    </section>
  )
}
