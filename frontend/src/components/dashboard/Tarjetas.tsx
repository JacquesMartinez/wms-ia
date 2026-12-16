import { ArrowLeftRight, CircleCheck, TriangleAlert, Warehouse } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Dashboard } from '../../api/dashboard'
import { panel } from '../ui/estilos'
import { Medidor } from '../ui/Medidor'
import { kg, m3, pct1 } from './utils'

const PUNTO = { verde: 'bg-green-600', amarillo: 'bg-yellow-500', rojo: 'bg-red-600' } as const
const NIVEL = { verde: 'Con espacio', amarillo: 'Se está llenando', rojo: 'Casi lleno' } as const

function Medida({ nombre, pct, children }: { nombre: string; pct: number; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-tinta-tenue">{nombre} · {pct1(pct)}</dt>
      <dd className="text-[0.9375rem]">{children}</dd>
    </div>
  )
}

export function Tarjetas({ d }: { d: Dashboard }) {
  const o = d.ocupacion_general
  const bajo = d.bajo_minimo.length
  return (
    <section aria-label="Resumen" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <article aria-label="Ocupación general" data-color={o.color} className={`${panel} space-y-4 p-5 sm:col-span-2`}>
        <div className="flex items-center justify-between gap-3">
          <h3 className="flex items-center gap-2 font-medium text-tinta-suave"><Warehouse aria-hidden="true" className="size-5" />Ocupación general</h3>
          <p className="flex items-center gap-2 text-sm text-tinta-suave"><span aria-hidden="true" className={`size-2.5 rounded-full ${PUNTO[o.color]}`} />{NIVEL[o.color]}</p>
        </div>
        <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
          <p className="text-5xl font-semibold tracking-tight">{pct1(o.pct)}</p>
          <dl className="flex flex-wrap gap-x-8 gap-y-2">
            <Medida nombre="Peso" pct={o.pct_kg}>{kg(o.carga_kg)} de {kg(o.capacidad_kg)}</Medida>
            <Medida nombre="Volumen" pct={o.pct_m3}>{m3(o.carga_m3)} de {m3(o.capacidad_m3)}</Medida>
          </dl>
        </div>
        <Medidor pct={o.pct} color={o.color} grande />
      </article>
      <article aria-label="Productos bajo mínimo" data-color={bajo > 0 ? 'rojo' : 'verde'} className={`${panel} flex flex-col justify-between gap-4 p-5`}>
        <h3 className="flex items-center gap-2 font-medium text-tinta-suave">
          {bajo > 0 ? <TriangleAlert aria-hidden="true" className="size-5 text-red-600" /> : <CircleCheck aria-hidden="true" className="size-5 text-green-600" />}
          Productos bajo mínimo
        </h3>
        <div>
          <p className={`text-5xl font-semibold tracking-tight ${bajo > 0 ? 'text-red-700' : ''}`}>{bajo}</p>
          <p className="mt-1 text-sm text-tinta-tenue">{bajo > 0 ? 'Hay que reponer' : 'Nada que reponer'}</p>
        </div>
      </article>
      <article aria-label="Movimientos de hoy" className={`${panel} flex flex-col justify-between gap-4 p-5`}>
        <h3 className="flex items-center gap-2 font-medium text-tinta-suave"><ArrowLeftRight aria-hidden="true" className="size-5" />Movimientos de hoy</h3>
        <div>
          <p className="text-5xl font-semibold tracking-tight">{d.movimientos_hoy}</p>
          <p className="mt-1 text-sm text-tinta-tenue">Incluye los ajustes</p>
        </div>
      </article>
    </section>
  )
}
