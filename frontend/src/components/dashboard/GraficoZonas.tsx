import { Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { OcupacionZona } from '../../api/dashboard'
import { panel, tituloPanel } from '../ui/estilos'
import { HEX_COLOR, kg, m3, pct1 } from './utils'

interface Punto {
  nombre: string
  pct: number
  z: OcupacionZona
}

const EJE = { fill: 'var(--color-tinta-tenue)', fontSize: 13 }
const LINEA = 'var(--color-linea)'
/** Límites de RN-11: solo se dibujan como referencia; el color lo calcula el backend. */
const LIMITES = [{ y: 70, texto: 'Amarillo 70 %' }, { y: 90, texto: 'Rojo 90 %' }] as const

function Detalle({ active, payload }: { active?: boolean; payload?: ReadonlyArray<{ payload: Punto }> }) {
  if (!active || !payload?.length) return null
  const { z } = payload[0].payload
  return (
    <div className="rounded-control border border-linea bg-white p-3 text-sm shadow-flotante">
      <p className="font-semibold">{z.zona.nombre}</p>
      <p className="text-lg font-semibold">{pct1(z.pct)}</p>
      <p className="text-tinta-suave">{kg(z.carga_kg)} de {kg(z.capacidad_kg)}</p>
      <p className="text-tinta-suave">{m3(z.carga_m3)} de {m3(z.capacidad_m3)}</p>
    </div>
  )
}

function Barras({ datos }: { datos: Punto[] }) {
  return (
    <div className="min-h-60 flex-1" role="img" aria-label="Gráfico de barras de ocupación por zona">
      <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={100}>
        <BarChart data={datos} margin={{ top: 8, right: 92, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} stroke={LINEA} />
          <XAxis dataKey="nombre" tick={EJE} tickLine={false} axisLine={{ stroke: 'var(--color-borde)' }} />
          <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} unit=" %" tick={EJE} tickLine={false} axisLine={false} />
          <Tooltip content={<Detalle />} cursor={{ fill: 'var(--color-lienzo)' }} />
          {LIMITES.map((l) => (
            <ReferenceLine key={l.y} y={l.y} stroke="var(--color-tinta-tenue)" strokeWidth={1.5} strokeDasharray="6 4" label={{ value: l.texto, position: 'right', ...EJE }} />
          ))}
          <Bar dataKey="pct" isAnimationActive={false} maxBarSize={24} radius={[4, 4, 0, 0]}>
            <LabelList dataKey="pct" position="top" formatter={(v: unknown) => pct1(Number(v)).replace(' ', '\u00a0')} fill="var(--color-tinta)" fontSize={13} fontWeight={600} />
            {datos.map((p) => <Cell key={p.z.zona.id} fill={HEX_COLOR[p.z.color]} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function GraficoZonas({ zonas }: { zonas: OcupacionZona[] }) {
  // En el eje va "Zona A", como en las rutas de ubicación; el nombre largo está en la lista.
  const datos: Punto[] = zonas.map((z) => ({ nombre: `Zona ${z.zona.codigo}`, pct: z.pct, z }))
  return (
    <section aria-label="Ocupación por zona" className={`${panel} flex flex-col gap-5 p-5`}>
      <h3 className={tituloPanel}>Ocupación por zona</h3>
      {zonas.length === 0 ? (
        <p className="text-tinta-suave">No hay zonas registradas.</p>
      ) : (
        <>
          <Barras datos={datos} />
          {/* Alternativa accesible (y legible en tablet sin hover). */}
          <ul aria-label="Detalle por zona" className="divide-y divide-linea border-t border-linea">
            {zonas.map((z) => (
              <li key={z.zona.id} data-color={z.color} className="flex items-center gap-3 py-3 last:pb-0">
                <span aria-hidden="true" className="flex size-9 shrink-0 items-center justify-center rounded-control bg-marca-50 font-semibold text-marca-700">{z.zona.codigo}</span>
                <span className="min-w-0 flex-1 font-medium">{z.zona.nombre}<span className="sr-only">: </span></span>
                <span className="shrink-0 text-right leading-snug">
                  <strong className="font-semibold">{pct1(z.pct)}</strong>{' '}
                  <span className="block text-sm text-tinta-tenue">({kg(z.carga_kg)} · {m3(z.carga_m3)})</span>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
