import type { MovimientoHistorial } from '../../api/historial'
import { num } from '../dashboard/utils'
import { botonSecundario } from '../usuarios/estilos'
import { fechaLegible, ubicacionesDe } from './utils'

interface Props {
  movimientos: MovimientoHistorial[]
  /** Solo admin y supervisor (AC-21): sin esto no se renderiza ningún botón de acción. */
  puedeCorregir: boolean
  onCorregir: (m: MovimientoHistorial) => void
}

function Accion({ m, onCorregir }: { m: MovimientoHistorial; onCorregir: (m: MovimientoHistorial) => void }) {
  // Un AJUSTE no se ajusta (AC-61): no se ofrece el botón.
  if (m.tipo === 'AJUSTE') return null
  if (m.ajustado_por_id !== null) {
    return (
      <div>
        <button type="button" disabled aria-describedby={`ya-${m.id}`} className={`${botonSecundario} cursor-not-allowed`}>
          Corregir
        </button>
        <p id={`ya-${m.id}`} className="mt-1 text-xs text-slate-500">
          Ya corregido por el ajuste #{m.ajustado_por_id}. Solo se permite un ajuste por movimiento.
        </p>
      </div>
    )
  }
  return (
    <button type="button" className={botonSecundario} aria-label={`Corregir movimiento ${m.id}`} onClick={() => onCorregir(m)}>
      Corregir
    </button>
  )
}

export function TablaHistorial({ movimientos, puedeCorregir, onCorregir }: Props) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-left">
        <caption className="sr-only">Historial de movimientos</caption>
        <thead className="bg-slate-50 text-sm text-slate-600">
          <tr>
            <th scope="col" className="px-3 py-3 font-medium">Fecha</th>
            <th scope="col" className="px-3 py-3 font-medium">Tipo</th>
            <th scope="col" className="px-3 py-3 font-medium">Producto</th>
            <th scope="col" className="px-3 py-3 text-right font-medium">Cantidad</th>
            <th scope="col" className="px-3 py-3 font-medium">Ubicación</th>
            <th scope="col" className="px-3 py-3 font-medium">Usuario</th>
            {puedeCorregir && <th scope="col" className="px-3 py-3 font-medium">Acción</th>}
          </tr>
        </thead>
        <tbody>
          {movimientos.map((m) => (
            <tr key={m.id} className="border-t border-slate-100 align-top">
              <td className="whitespace-nowrap px-3 py-3">{fechaLegible(m.fecha)}</td>
              <td className="px-3 py-3 font-medium">
                {m.tipo}
                {m.tipo === 'AJUSTE' && m.movimiento_ref_id !== null && <span className="block text-xs font-normal text-slate-500">corrige #{m.movimiento_ref_id}</span>}
              </td>
              <td className="px-3 py-3">
                <strong>{m.producto.sku}</strong> · {m.producto.nombre}
                {m.motivo && <span className="block text-sm text-slate-500">Motivo: {m.motivo}</span>}
              </td>
              <td className="px-3 py-3 text-right font-semibold">{num(m.cantidad)}</td>
              <td className="px-3 py-3 text-sm">{ubicacionesDe(m)}</td>
              <td className="px-3 py-3">{m.usuario.nombre}</td>
              {puedeCorregir && (
                <td className="px-3 py-3">
                  <Accion m={m} onCorregir={onCorregir} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
