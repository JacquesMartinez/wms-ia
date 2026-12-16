import { Search, X } from 'lucide-react'
import { useState } from 'react'
import { useBuscarProductos, type ProductoBusqueda } from '../../api/movimientos'
import { Cargando } from '../ui/Estados'
import { campo, codigo, etiqueta } from '../ui/estilos'

interface Props {
  seleccionado: ProductoBusqueda | null
  onSeleccionar: (p: ProductoBusqueda | null) => void
  /** Los resultados se abren sobre el contenido: para una fila de filtros, donde no deben empujar la página. */
  flotante?: boolean
}

export function BuscadorProducto({ seleccionado, onSeleccionar, flotante = false }: Props) {
  const [q, setQ] = useState('')
  const busqueda = useBuscarProductos(seleccionado ? '' : q)

  if (seleccionado) {
    return (
      <div className="min-w-0">
        <p className={etiqueta}>Producto</p>
        <div className="mt-1.5 flex min-h-12 items-center gap-2 rounded-control border border-marca-300 bg-marca-50 pl-3.5">
          <p className="min-w-0 flex-1 truncate" title={seleccionado.nombre}>
            <strong className="font-semibold">{seleccionado.sku}</strong> · {seleccionado.nombre}
          </p>
          <button
            type="button"
            onClick={() => onSeleccionar(null)}
            aria-label="Cambiar producto"
            title="Cambiar producto"
            className="flex size-12 shrink-0 items-center justify-center rounded-control text-marca-700 hover:bg-marca-100"
          >
            <X aria-hidden="true" className="size-5" />
          </button>
        </div>
      </div>
    )
  }
  const items = busqueda.data?.items ?? []
  const hayMensaje = busqueda.isFetching || busqueda.isError || busqueda.isSuccess
  return (
    <div className="relative min-w-0">
      <label htmlFor="producto-q" className={etiqueta}>
        Producto (nombre o SKU)
      </label>
      <div className="relative">
        <Search aria-hidden="true" className="pointer-events-none absolute bottom-3.5 left-3.5 size-5 text-tinta-tenue" />
        <input id="producto-q" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Escape' && setQ('')} autoComplete="off" placeholder="Ej.: filtro o AUT-001" className={`${campo} pl-11`} />
      </div>
      {hayMensaje && (
        <div className={flotante ? 'absolute inset-x-0 top-full z-20 mt-1 max-h-80 overflow-y-auto rounded-control border border-linea bg-white p-2 shadow-flotante' : 'mt-2'}>
          {busqueda.isFetching && <Cargando>Buscando…</Cargando>}
          {busqueda.isError && <p role="alert" className="px-2 py-1 text-red-700">No se pudo buscar productos.</p>}
          {busqueda.isSuccess && items.length === 0 && <p className="px-2 py-1 text-tinta-suave">Sin resultados para “{q.trim()}”.</p>}
          {items.length > 0 && (
            <ul className={flotante ? '' : 'divide-y divide-linea overflow-hidden rounded-control border border-linea'} aria-label="Resultados de productos">
              {items.map((p) => (
                <li key={p.id}>
                  <button type="button" onClick={() => onSeleccionar(p)} className="flex min-h-12 w-full items-center gap-3 rounded-lg px-3 py-2 text-left hover:bg-marca-50">
                    <span className={`${codigo} w-18 shrink-0`}>{p.sku}</span>
                    <span className="font-medium">{p.nombre}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
