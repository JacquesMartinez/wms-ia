import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import type { MovimientoHistorial } from '../../api/historial'
import { useCorregirMovimiento } from '../../api/historial'
import { mensajeError } from '../comun/mensajes'
import { num } from '../dashboard/utils'
import { botonPrimario, botonSecundario, campo } from '../usuarios/estilos'
import { fechaLegible, ubicacionesDe } from './utils'

export const MIN_MOTIVO = 3

/** Diálogo de corrección (AC-20, AC-61, AC-62): el ajuste es siempre el inverso total del original. */
export function DialogoCorregir({ movimiento, onCerrar }: { movimiento: MovimientoHistorial; onCerrar: () => void }) {
  const corregir = useCorregirMovimiento()
  const [motivo, setMotivo] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [hecho, setHecho] = useState(false)
  const valido = motivo.trim().length >= MIN_MOTIVO

  async function enviar(e: FormEvent) {
    e.preventDefault()
    if (!valido || corregir.isPending) return
    setError(null)
    try {
      await corregir.mutateAsync({ id: movimiento.id, motivo: motivo.trim() })
      setHecho(true)
    } catch (err) {
      setError(mensajeError(err))
    }
  }

  return (
    <div className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/50 p-4" role="presentation">
      <div role="dialog" aria-modal="true" aria-labelledby="corregir-titulo" className="max-h-full w-full max-w-xl space-y-4 overflow-y-auto rounded-xl bg-white p-5 shadow-xl">
        <h3 id="corregir-titulo" className="text-lg font-semibold">
          Corregir movimiento #{movimiento.id}
        </h3>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 rounded-lg bg-slate-50 p-3">
          <dt className="text-slate-500">Tipo</dt>
          <dd>{movimiento.tipo}</dd>
          <dt className="text-slate-500">Producto</dt>
          <dd>{movimiento.producto.sku} · {movimiento.producto.nombre}</dd>
          <dt className="text-slate-500">Cantidad</dt>
          <dd>{num(movimiento.cantidad)}</dd>
          <dt className="text-slate-500">Ubicación</dt>
          <dd>{ubicacionesDe(movimiento)}</dd>
          <dt className="text-slate-500">Fecha</dt>
          <dd>{fechaLegible(movimiento.fecha)} · {movimiento.usuario.nombre}</dd>
        </dl>

        {hecho ? (
          <div className="space-y-3">
            <p role="status" className="rounded-lg bg-green-50 p-3 text-green-800">
              Listo: se creó el ajuste y el stock quedó corregido. El movimiento original se conserva en el historial.
            </p>
            <p className="text-slate-700">Si la cantidad era otra, ahora registra el movimiento correcto.</p>
            <div className="flex flex-wrap gap-3">
              <Link to="/movimientos/nuevo" className={`${botonPrimario} flex min-h-12 items-center`}>
                Registrar el movimiento correcto
              </Link>
              <button type="button" className={botonSecundario} onClick={onCerrar}>
                Cerrar
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={enviar} className="space-y-3" aria-label="Corregir movimiento">
            <p className="rounded-lg bg-blue-50 p-3 text-sm text-blue-900">
              El ajuste es siempre <strong>total</strong>: deshace el movimiento completo y no se puede cambiar solo la cantidad. Para cambiar una cantidad (&quot;eran 8, no 10&quot;),
              crea este ajuste total y luego registra un movimiento nuevo con la cantidad correcta.
            </p>
            <label className="block">
              <span className="text-sm font-medium">Motivo de la corrección (mínimo {MIN_MOTIVO} caracteres)</span>
              <textarea className={campo} rows={3} value={motivo} onChange={(e) => setMotivo(e.target.value)} required minLength={MIN_MOTIVO} autoFocus />
            </label>
            {error && (
              <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">
                {error}
              </p>
            )}
            <div className="flex flex-wrap gap-3">
              <button type="submit" className={botonPrimario} disabled={!valido || corregir.isPending}>
                {corregir.isPending ? 'Corrigiendo…' : 'Crear ajuste total'}
              </button>
              <button type="button" className={botonSecundario} onClick={onCerrar} disabled={corregir.isPending}>
                Cancelar
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
