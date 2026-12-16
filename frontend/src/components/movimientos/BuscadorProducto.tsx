import { useState } from 'react'
import { useBuscarProductos, type ProductoBusqueda } from '../../api/movimientos'

interface Props {
  seleccionado: ProductoBusqueda | null
  onSeleccionar: (p: ProductoBusqueda | null) => void
}

export function BuscadorProducto({ seleccionado, onSeleccionar }: Props) {
  const [q, setQ] = useState('')
  const busqueda = useBuscarProductos(seleccionado ? '' : q)

  if (seleccionado) {
    return (
      <div className="flex items-center justify-between gap-3 rounded-lg border border-slate-300 bg-white p-3">
        <span>
          <strong>{seleccionado.sku}</strong> · {seleccionado.nombre}
        </span>
        <button type="button" onClick={() => onSeleccionar(null)} className="min-h-12 rounded-lg border border-slate-300 px-4 font-medium">
          Cambiar producto
        </button>
      </div>
    )
  }
  const items = busqueda.data?.items ?? []
  return (
    <div className="space-y-2">
      <label htmlFor="producto-q" className="block font-medium">
        Producto (nombre o SKU)
      </label>
      <input
        id="producto-q"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        autoComplete="off"
        className="min-h-12 w-full rounded-lg border border-slate-300 p-3 text-lg"
      />
      {busqueda.isFetching && <p role="status" className="text-slate-500">Buscando…</p>}
      {busqueda.isError && <p role="alert" className="text-red-700">No se pudo buscar productos.</p>}
      {busqueda.isSuccess && items.length === 0 && <p className="text-slate-500">Sin resultados para “{q.trim()}”.</p>}
      {items.length > 0 && (
        <ul className="space-y-1" aria-label="Resultados de productos">
          {items.map((p) => (
            <li key={p.id}>
              <button
                type="button"
                onClick={() => onSeleccionar(p)}
                className="min-h-12 w-full rounded-lg border border-slate-300 bg-white px-4 text-left"
              >
                <strong>{p.sku}</strong> · {p.nombre}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
