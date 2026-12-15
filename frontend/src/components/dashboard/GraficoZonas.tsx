import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { OcupacionZona } from '../../api/dashboard'
import { HEX_COLOR, num, pct1 } from './utils'

interface Punto {
  nombre: string
  pct: number
  z: OcupacionZona
}

function Detalle({ active, payload }: { active?: boolean; payload?: ReadonlyArray<{ payload: Punto }> }) {
  if (!active || !payload?.length) return null
  const { z } = payload[0].payload
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3 text-sm shadow">
      <p className="font-semibold">{z.zona.nombre}</p>
      <p>{pct1(z.pct)}</p>
      <p>{num(z.carga_kg)} / {num(z.capacidad_kg)} kg</p>
      <p>{num(z.carga_m3)} / {num(z.capacidad_m3)} m³</p>
    </div>
  )
}

export function GraficoZonas({ zonas }: { zonas: OcupacionZona[] }) {
  const datos: Punto[] = zonas.map((z) => ({ nombre: z.zona.nombre, pct: z.pct, z }))
  return (
    <section aria-label="Ocupación por zona" className="rounded-xl border border-slate-200 bg-white p-4">
      <h3 className="mb-2 font-semibold">Ocupación por zona</h3>
      {zonas.length === 0 ? (
        <p className="text-slate-500">No hay zonas registradas.</p>
      ) : (
        <>
          <div className="h-64" role="img" aria-label="Gráfico de barras de ocupación por zona">
            <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={100}>
              <BarChart data={datos}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="nombre" />
                <YAxis domain={[0, 100]} unit=" %" />
                <Tooltip content={<Detalle />} />
                <Bar dataKey="pct" isAnimationActive={false}>
                  {datos.map((p) => (
                    <Cell key={p.z.zona.id} fill={HEX_COLOR[p.z.color]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          {/* Alternativa accesible (y legible en tablet sin hover). */}
          <ul aria-label="Detalle por zona" className="mt-2 grid gap-1 text-sm sm:grid-cols-2">
            {zonas.map((z) => (
              <li key={z.zona.id} data-color={z.color}>
                {z.zona.nombre}: {pct1(z.pct)} ({num(z.carga_kg)} kg · {num(z.carga_m3)} m³)
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
