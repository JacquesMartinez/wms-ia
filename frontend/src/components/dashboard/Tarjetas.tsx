import type { Dashboard } from '../../api/dashboard'
import { CLASE_COLOR, pct1 } from './utils'

const base = 'rounded-xl border-2 p-4'

export function Tarjetas({ d }: { d: Dashboard }) {
  const o = d.ocupacion_general
  const bajo = d.bajo_minimo.length
  return (
    <section aria-label="Resumen" className="grid gap-4 sm:grid-cols-3">
      <article aria-label="Ocupación general" data-color={o.color} className={`${base} ${CLASE_COLOR[o.color]}`}>
        <h3 className="text-sm font-medium">Ocupación general</h3>
        <p className="text-4xl font-bold">{pct1(o.pct)}</p>
      </article>
      <article
        aria-label="Productos bajo mínimo"
        data-color={bajo > 0 ? 'rojo' : 'verde'}
        className={`${base} ${bajo > 0 ? CLASE_COLOR.rojo : 'border-slate-200 bg-white'}`}
      >
        <h3 className="text-sm font-medium">Productos bajo mínimo</h3>
        <p className="text-4xl font-bold">{bajo}</p>
      </article>
      <article aria-label="Movimientos de hoy" className={`${base} border-slate-200 bg-white`}>
        <h3 className="text-sm font-medium">Movimientos de hoy</h3>
        <p className="text-4xl font-bold">{d.movimientos_hoy}</p>
      </article>
    </section>
  )
}
