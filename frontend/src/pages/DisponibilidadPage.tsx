import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { LIMITE_BUSQUEDA_STOCK, MIN_BUSQUEDA_STOCK, useBuscarStock, type StockProductoBuscado } from '../api/stock'
import { rutaVer3D } from '../almacen3d/niveles'
import { mensajeError } from '../components/comun/mensajes'
import { num } from '../components/dashboard/utils'
import { useRetraso } from '../hooks/useRetraso'

/** Espera tras la última tecla antes de consultar. */
export const RETRASO_DISPONIBILIDAD_MS = 300

function TarjetaProducto({ r }: { r: StockProductoBuscado }) {
  const nivelIds = r.ubicaciones.map((u) => u.nivel_id)
  return (
    <li className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-lg font-semibold">
            {r.producto.sku} · {r.producto.nombre}
          </p>
          {r.sin_stock ? (
            <p className="mt-1 inline-block rounded-full bg-slate-200 px-3 py-1 text-sm font-semibold text-slate-700">Sin stock</p>
          ) : (
            <p className="mt-1 text-slate-700">
              Total: <strong className="text-xl">{num(r.total)}</strong>
            </p>
          )}
        </div>
        {!r.sin_stock && (
          <Link to={rutaVer3D(nivelIds)} className="flex min-h-12 items-center rounded-lg border border-slate-300 px-4 font-medium hover:bg-slate-100">
            Ver en 3D
          </Link>
        )}
      </div>
      {!r.sin_stock && (
        <table className="w-full text-left">
          <caption className="sr-only">Ubicaciones de {r.producto.nombre}</caption>
          <thead className="text-sm text-slate-500">
            <tr>
              <th scope="col" className="py-2 pr-3 font-medium">Ubicación</th>
              <th scope="col" className="py-2 text-right font-medium">Cantidad</th>
            </tr>
          </thead>
          <tbody>
            {r.ubicaciones.map((u) => (
              <tr key={u.nivel_id} className="border-t border-slate-100">
                <td className="py-3 pr-3 text-lg">{u.ruta}</td>
                <td className="py-3 text-right text-lg font-semibold">{num(u.cantidad)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </li>
  )
}

/** Disponibilidad (AC-23, AC-29): los cuatro roles, solo lectura. */
export function DisponibilidadPage() {
  const [texto, setTexto] = useState('')
  const [consulta, adelantar] = useRetraso(texto.trim(), RETRASO_DISPONIBILIDAD_MS)
  const termino = texto.trim()
  const busqueda = useBuscarStock(consulta)
  const corto = termino.length > 0 && termino.length < MIN_BUSQUEDA_STOCK
  // isSuccess también es true con los datos provisionales de la búsqueda anterior: esos no son de este término.
  const resultados = consulta === termino && busqueda.isSuccess && !busqueda.isPlaceholderData ? busqueda.data : null

  function enviar(e: FormEvent) {
    e.preventDefault()
    adelantar(termino)
  }

  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Disponibilidad</h2>
      <form onSubmit={enviar} role="search" className="max-w-3xl space-y-1">
        <label htmlFor="disp-q" className="block font-medium">
          Buscar producto por SKU o nombre
        </label>
        <input
          id="disp-q"
          type="search"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          autoComplete="off"
          autoFocus
          placeholder="Ej.: AUT-001 o filtro de aceite"
          className="min-h-14 w-full rounded-lg border border-slate-300 bg-white p-3 text-lg"
        />
      </form>

      {termino.length === 0 && <p className="text-slate-500">Escribe al menos {MIN_BUSQUEDA_STOCK} letras del SKU o del nombre para ver cuánto hay y dónde está.</p>}
      {corto && <p className="text-slate-500">Escribe al menos {MIN_BUSQUEDA_STOCK} caracteres.</p>}
      {!corto && termino.length > 0 && busqueda.isFetching && <p role="status" aria-busy="true" className="text-slate-500">Buscando…</p>}
      {busqueda.isError && !corto && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">
          {mensajeError(busqueda.error)}
        </p>
      )}
      {!corto && resultados && resultados.length === 0 && <p className="text-slate-600">No hay productos que coincidan con “{termino}”.</p>}
      {!corto && resultados && resultados.length > 0 && (
        <ul className="space-y-3" aria-label="Resultados de disponibilidad">
          {resultados.map((r) => (
            <TarjetaProducto key={r.producto.id} r={r} />
          ))}
        </ul>
      )}
      {!corto && resultados?.length === LIMITE_BUSQUEDA_STOCK && (
        <p className="text-slate-600">Se muestran los primeros {LIMITE_BUSQUEDA_STOCK} productos. Escribe más letras o el SKU para acotar.</p>
      )}
    </section>
  )
}
