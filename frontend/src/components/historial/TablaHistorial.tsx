import { Undo2 } from 'lucide-react'
import type { MovimientoHistorial } from '../../api/historial'
import { num } from '../dashboard/utils'
import { botonSecundario, codigo, panel } from '../ui/estilos'
import { InsigniaTipo, Recorrido } from '../ui/Movimiento'
import { fechaLegible } from './utils'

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
      <div className="max-w-52">
        <button type="button" disabled aria-describedby={`ya-${m.id}`} className={`${botonSecundario} cursor-not-allowed`}>
          <Undo2 aria-hidden="true" className="size-4" />
          Corregir
        </button>
        <p id={`ya-${m.id}`} className="mt-1.5 text-xs text-tinta-tenue">
          Ya corregido por el ajuste #{m.ajustado_por_id}. Solo se permite un ajuste por movimiento.
        </p>
      </div>
    )
  }
  return (
    <button type="button" className={botonSecundario} aria-label={`Corregir movimiento ${m.id}`} onClick={() => onCorregir(m)}>
      <Undo2 aria-hidden="true" className="size-4" />
      Corregir
    </button>
  )
}

function Fila({ m, puedeCorregir, onCorregir }: { m: MovimientoHistorial } & Omit<Props, 'movimientos'>) {
  return (
    <tr>
      <td data-celda="registrado">
        <p className="whitespace-nowrap tabular-nums">{fechaLegible(m.fecha)}</p>
        <p className="text-sm text-tinta-tenue">{m.usuario.nombre}</p>
      </td>
      <td data-celda="tipo">
        <InsigniaTipo tipo={m.tipo} />
        {m.tipo === 'AJUSTE' && m.movimiento_ref_id !== null && <p className="mt-1 text-sm text-tinta-tenue">corrige #{m.movimiento_ref_id}</p>}
      </td>
      <td className="min-w-40">
        <p className="font-medium">{m.producto.nombre}</p>
        <p className={codigo}>{m.producto.sku}</p>
        {m.motivo && <p className="mt-1 text-sm text-tinta-suave">Motivo: {m.motivo}</p>}
      </td>
      <td data-celda="cantidad" className="num font-semibold">{num(m.cantidad)}</td>
      <td data-celda="ubicacion"><Recorrido origen={m.origen} destino={m.destino} /></td>
      {puedeCorregir && <td data-celda="accion"><Accion m={m} onCorregir={onCorregir} /></td>}
    </tr>
  )
}

export function TablaHistorial({ movimientos, puedeCorregir, onCorregir }: Props) {
  return (
    <div className={`${panel} overflow-x-auto`}>
      <table className="tabla tabla-fichas">
        <caption className="sr-only">Historial de movimientos</caption>
        <thead>
          <tr>
            <th scope="col">Registrado</th>
            <th scope="col">Tipo</th>
            <th scope="col">Producto</th>
            <th scope="col" className="num">Cantidad</th>
            <th scope="col">Ubicación</th>
            {puedeCorregir && <th scope="col">Acción</th>}
          </tr>
        </thead>
        <tbody>
          {movimientos.map((m) => <Fila key={m.id} m={m} puedeCorregir={puedeCorregir} onCorregir={onCorregir} />)}
        </tbody>
      </table>
    </div>
  )
}
