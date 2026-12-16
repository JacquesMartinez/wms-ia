import { LocateFixed, X } from 'lucide-react'
import { ApiError } from '../../api/cliente'
import { useNivelDetalle } from '../../api/almacen'
import { CLASE_COLOR, kg, m3, num, pct1 } from '../dashboard/utils'
import { fechaLegible } from '../historial/utils'
import { Aviso } from '../ui/Aviso'
import { Cargando } from '../ui/Estados'
import { botonPrimario, botonSecundario, codigo, panel } from '../ui/estilos'
import { Medidor } from '../ui/Medidor'
import { InsigniaTipo } from '../ui/Movimiento'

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
    <aside aria-label="Detalle del nivel" className={`${panel} w-full animate-entrar space-y-5 p-5`}>
      <div className="flex items-start justify-between gap-3">
        <h3 className="pt-1.5 text-lg leading-snug font-semibold text-balance">{d ? d.nivel.ruta : `Nivel ${nivelId}`}</h3>
        <button type="button" onClick={onCerrar} aria-label="Cerrar" title="Cerrar" className="-mt-1 -mr-2 flex size-12 shrink-0 items-center justify-center rounded-control text-tinta-tenue hover:bg-lienzo hover:text-tinta">
          <X aria-hidden="true" className="size-5" />
        </button>
      </div>

      {onEstoyAqui && (esOrigen ? (
        <Aviso tono="ruta">Este nivel es el origen de la ruta.</Aviso>
      ) : (
        <button type="button" onClick={() => onEstoyAqui(nivelId, d?.nivel.ruta ?? null)} className={`${botonPrimario} w-full`}>
          <LocateFixed aria-hidden="true" className="size-5" />
          Estoy aquí
        </button>
      ))}

      {q.isPending && <Cargando>Cargando detalle…</Cargando>}
      {q.isError && (
        <div className="space-y-3">
          <Aviso tono="error" rol="alert">{mensaje(q.error)}</Aviso>
          <button type="button" onClick={() => void q.refetch()} className={botonSecundario}>
            Reintentar
          </button>
        </div>
      )}

      {d && (
        <>
          <section aria-label="Capacidad" className={`space-y-2 rounded-control border p-4 ${CLASE_COLOR[d.color]}`}>
            <p className="text-3xl font-semibold tracking-tight">{pct1(d.ocupacion_pct)}</p>
            <Medidor pct={d.ocupacion_pct} color={d.color} />
            <p className="text-sm">{kg(d.carga_kg)} de {kg(d.nivel.capacidad_kg)}</p>
            <p className="text-sm">{m3(d.carga_m3)} de {m3(d.nivel.capacidad_m3)}</p>
          </section>

          <section aria-label="Contenido" className="space-y-2">
            <h4 className="font-semibold">Contenido</h4>
            {d.contenido.length === 0 ? (
              <p className="text-tinta-suave">Este nivel está vacío.</p>
            ) : (
              <ul className="divide-y divide-linea">
                {d.contenido.map((c) => (
                  <li key={c.producto.id} className="flex items-center justify-between gap-3 py-2.5">
                    <span>
                      <span className="font-medium">{c.producto.nombre}</span>
                      <span className={`${codigo} block`}>{c.producto.sku}</span>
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
              <p className="text-tinta-suave">Todavía no hay movimientos en este nivel.</p>
            ) : (
              <ul className="divide-y divide-linea">
                {d.ultimos_movimientos.slice(0, MAX_MOVIMIENTOS).map((m) => (
                  <li key={m.id} className="space-y-1 py-3 text-[0.9375rem]">
                    <div className="flex items-center justify-between gap-3">
                      <InsigniaTipo tipo={m.tipo} />
                      <span className="font-semibold">{num(m.cantidad)}</span>
                    </div>
                    <p>{m.producto.nombre}</p>
                    <p className="text-sm text-tinta-tenue">{fechaLegible(m.fecha)} · {m.usuario.nombre}</p>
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
