import { totalDe, type Ruta, type ResultadoBusqueda } from '../../api/almacen'
import { metros, num } from '../dashboard/utils'
import { Aviso } from '../ui/Aviso'
import { Cargando } from '../ui/Estados'
import { codigo } from '../ui/estilos'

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
    <section aria-label="Producto elegido" className="space-y-3 rounded-control border border-fuchsia-200 bg-fuchsia-50 p-4">
      <p>
        <strong>{producto.nombre}</strong> <span className={codigo}>{producto.sku}</span> ·{' '}
        <span className="font-semibold">{num(totalDe(resultado))} en total</span>
      </p>
      {niveles.length === 0 && <p className="text-tinta-suave">Este producto no tiene stock en el almacén.</p>}
      {niveles.length > 0 && !niveles.some((n) => enModelo.has(n.nivel_id)) && (
        <p role="status" className="text-amber-950">Ninguna de sus ubicaciones aparece en el modelo 3D publicado.</p>
      )}
      {niveles.length === 1 && (
        <p className="text-tinta">{niveles[0].ruta} · {num(niveles[0].cantidad)}</p>
      )}
      {niveles.length > 1 && (
        <fieldset className="space-y-2">
          <legend className="mb-2 text-sm font-medium text-tinta-suave">Ruta hacia</legend>
          {niveles.map((n) => (
            <label key={n.nivel_id} className="flex min-h-12 cursor-pointer items-center gap-3 rounded-control border border-fuchsia-200 bg-white px-3 py-2 has-checked:border-fuchsia-500">
              <input
                type="radio"
                name="destino-ruta"
                className="size-5 shrink-0 accent-fuchsia-600"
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
  if (ruta.isPending) return <Cargando>Calculando la ruta…</Cargando>
  if (ruta.isError) {
    return (
      <Aviso tono="error" rol="alert">
        No se pudo calcular la ruta: {mensajeError(ruta.error)}{' '}
        <button type="button" onClick={() => void ruta.refetch()} className="font-medium underline">Reintentar</button>
      </Aviso>
    )
  }
  const d = ruta.data
  if (!d) return null
  if (d.encontrada) {
    return (
      <Aviso tono="ruta" rol="status">
        Ruta {desde ? `desde ${desde}` : 'desde la entrada'}
        {d.longitud_m !== null && <>: <strong>{metros(d.longitud_m)}</strong></>}
      </Aviso>
    )
  }
  return <Aviso tono="alerta" rol="status">{d.mensaje ?? 'No se encontró una ruta por los pasillos'}</Aviso>
}
