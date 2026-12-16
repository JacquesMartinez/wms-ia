import { totalDe, type Ruta, type ResultadoBusqueda } from '../../api/almacen'
import { metros, num } from '../dashboard/utils'

interface PropsProducto {
  resultado: ResultadoBusqueda
  /** Niveles de la búsqueda que existen en el modelo 3D publicado. */
  enModelo: ReadonlySet<number>
  destino: number | null
  onDestino: (nivelId: number) => void
}

/** Producto elegido: su cantidad total y los niveles resaltados; con varios, se elige hacia cuál va la ruta. */
export function ProductoEncontrado({ resultado, enModelo, destino, onDestino }: PropsProducto) {
  const { producto, niveles } = resultado
  return (
    <section aria-label="Producto elegido" className="space-y-2 rounded-xl border border-fuchsia-200 bg-fuchsia-50 p-3">
      <p>
        <strong>{producto.nombre}</strong> <span className="text-slate-600">{producto.sku}</span> ·{' '}
        <span className="font-semibold">{num(totalDe(resultado))} en total</span>
      </p>
      {niveles.length === 0 && <p className="text-slate-700">Este producto no tiene stock en el almacén.</p>}
      {niveles.length > 0 && !niveles.some((n) => enModelo.has(n.nivel_id)) && (
        <p role="status" className="text-amber-900">Ninguna de sus ubicaciones aparece en el modelo 3D publicado.</p>
      )}
      {niveles.length === 1 && (
        <p className="text-slate-800">{niveles[0].ruta} · {num(niveles[0].cantidad)}</p>
      )}
      {niveles.length > 1 && (
        <fieldset className="space-y-1">
          <legend className="font-medium">Ruta hacia</legend>
          {niveles.map((n) => (
            <label key={n.nivel_id} className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border border-fuchsia-200 bg-white px-3">
              <input
                type="radio"
                name="destino-ruta"
                className="size-5"
                checked={destino === n.nivel_id}
                disabled={!enModelo.has(n.nivel_id)}
                onChange={() => onDestino(n.nivel_id)}
              />
              <span>{n.ruta} · <span className="font-semibold">{num(n.cantidad)}</span></span>
            </label>
          ))}
        </fieldset>
      )}
    </section>
  )
}

interface PropsRuta {
  ruta: { isPending: boolean; isError: boolean; error: unknown; data: Ruta | undefined; refetch: () => unknown }
  /** Texto del origen ("Estoy aquí") o null si sale de la entrada. */
  desde: string | null
  mensajeError: (e: unknown) => string
}

/** Estado de la ruta: cargando, metros, aviso sin camino / sin layout (200 con bandera) o error de red. */
export function InfoRuta({ ruta, desde, mensajeError }: PropsRuta) {
  if (ruta.isPending) return <p role="status" aria-busy="true" className="text-slate-500">Calculando la ruta…</p>
  if (ruta.isError) {
    return (
      <p role="alert" className="rounded-lg border border-red-300 bg-red-50 p-3 text-red-800">
        No se pudo calcular la ruta: {mensajeError(ruta.error)}{' '}
        <button type="button" onClick={() => void ruta.refetch()} className="font-medium underline">Reintentar</button>
      </p>
    )
  }
  const d = ruta.data
  if (!d) return null
  if (d.encontrada) {
    return (
      <p role="status" className="rounded-lg border border-orange-300 bg-orange-50 p-3 text-orange-900">
        Ruta {desde ? `desde ${desde}` : 'desde la entrada'}
        {d.longitud_m !== null && <>: <strong>{metros(d.longitud_m)}</strong></>}
      </p>
    )
  }
  return (
    <p role="status" className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-amber-900">
      {d.mensaje ?? 'No se encontró una ruta por los pasillos'}
    </p>
  )
}
