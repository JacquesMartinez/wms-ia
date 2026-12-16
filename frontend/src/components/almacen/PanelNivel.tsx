import { ApiError } from '../../api/cliente'
import { useNivelDetalle } from '../../api/almacen'
import { CLASE_COLOR, fechaLocal, kg, m3, num, pct1 } from '../dashboard/utils'

const TIPO: Record<string, string> = { ENTRADA: 'Entrada', SALIDA: 'Salida', TRASLADO: 'Traslado', AJUSTE: 'Ajuste' }
const MAX_MOVIMIENTOS = 5

function mensaje(e: unknown): string {
  return e instanceof ApiError ? e.message : 'No se pudo contactar con el servidor.'
}

interface Props {
  nivelId: number
  onCerrar: () => void
  /** "Estoy aquí": usa este nivel como origen de la ruta (solo lectura, también para consulta). */
  onEstoyAqui?: (nivelId: number, ruta: string | null) => void
  esOrigen?: boolean
}

/** Detalle de un nivel (AC-47): ubicación, contenido, capacidad usada/total, % y últimos 5 movimientos. Solo lectura. */
export function PanelNivel({ nivelId, onCerrar, onEstoyAqui, esOrigen = false }: Props) {
  const q = useNivelDetalle(nivelId)
  const d = q.data
  return (
    <aside aria-label="Detalle del nivel" className="w-full space-y-4 rounded-xl border border-slate-200 bg-white p-4 lg:max-h-[calc(100vh-15rem)] lg:w-96 lg:shrink-0 lg:overflow-y-auto">
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-lg font-semibold">{d ? d.nivel.ruta : `Nivel ${nivelId}`}</h3>
        <button type="button" onClick={onCerrar} className="min-h-12 shrink-0 rounded-lg border border-slate-300 px-4 font-medium">
          Cerrar
        </button>
      </div>

      {onEstoyAqui && (esOrigen ? (
        <p className="rounded-lg border border-orange-300 bg-orange-50 p-3 font-medium text-orange-900">Este nivel es el origen de la ruta.</p>
      ) : (
        <button type="button" onClick={() => onEstoyAqui(nivelId, d?.nivel.ruta ?? null)} className="min-h-12 w-full rounded-lg bg-slate-800 px-4 font-medium text-white">
          Estoy aquí
        </button>
      ))}

      {q.isPending && <p role="status" aria-busy="true" className="text-slate-500">Cargando detalle…</p>}
      {q.isError && (
        <div className="space-y-2">
          <p role="alert" className="rounded-lg border border-red-300 bg-red-50 p-3 text-red-800">{mensaje(q.error)}</p>
          <button type="button" onClick={() => void q.refetch()} className="min-h-12 rounded-lg border border-slate-300 px-4 font-medium">
            Reintentar
          </button>
        </div>
      )}

      {d && (
        <>
          <section aria-label="Capacidad" className={`space-y-1 rounded-lg border-l-4 p-3 ${CLASE_COLOR[d.color]}`}>
            <p className="text-2xl font-bold">{pct1(d.ocupacion_pct)}</p>
            <p className="text-sm">{kg(d.carga_kg)} de {kg(d.nivel.capacidad_kg)}</p>
            <p className="text-sm">{m3(d.carga_m3)} de {m3(d.nivel.capacidad_m3)}</p>
          </section>

          <section aria-label="Contenido" className="space-y-2">
            <h4 className="font-semibold">Contenido</h4>
            {d.contenido.length === 0 ? (
              <p className="text-slate-500">Este nivel está vacío.</p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {d.contenido.map((c) => (
                  <li key={c.producto.id} className="flex justify-between gap-3 py-2">
                    <span>
                      <span className="font-medium">{c.producto.nombre}</span>
                      <span className="block text-sm text-slate-500">{c.producto.sku}</span>
                    </span>
                    <span className="font-semibold">{num(c.cantidad)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-label="Últimos movimientos" className="space-y-2">
            <h4 className="font-semibold">Últimos movimientos</h4>
            {d.ultimos_movimientos.length === 0 ? (
              <p className="text-slate-500">Todavía no hay movimientos en este nivel.</p>
            ) : (
              <ul className="space-y-2">
                {d.ultimos_movimientos.slice(0, MAX_MOVIMIENTOS).map((m) => (
                  <li key={m.id} className="rounded-lg bg-slate-50 p-2 text-sm">
                    <span className="font-medium">{TIPO[m.tipo] ?? m.tipo}</span> · {num(m.cantidad)} · {m.producto.nombre}
                    <span className="block text-slate-500">{fechaLocal(m.fecha)} · {m.usuario.nombre}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </aside>
  )
}
