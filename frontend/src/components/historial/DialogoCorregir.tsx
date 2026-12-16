import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import type { MovimientoHistorial } from '../../api/historial'
import { useCorregirMovimiento } from '../../api/historial'
import { mensajeError } from '../comun/mensajes'
import { num } from '../dashboard/utils'
import { Aviso } from '../ui/Aviso'
import { areaTexto, botonPrimario, botonSecundario, enlacePrimario, etiqueta } from '../ui/estilos'
import { Modal } from '../ui/Modal'
import { ETIQUETA_TIPO } from '../ui/tiposMovimiento'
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
    <Modal titulo={`Corregir movimiento #${movimiento.id}`} onCerrar={corregir.isPending ? undefined : onCerrar}>
      <dl className="grid grid-cols-[auto_1fr] gap-x-5 gap-y-1.5 rounded-control bg-lienzo p-4 text-[0.9375rem] [&_dt]:text-tinta-tenue">
        <dt>Tipo</dt>
        <dd>{ETIQUETA_TIPO[movimiento.tipo]}</dd>
        <dt>Producto</dt>
        <dd>{movimiento.producto.sku} · {movimiento.producto.nombre}</dd>
        <dt>Cantidad</dt>
        <dd className="font-semibold">{num(movimiento.cantidad)}</dd>
        <dt>Ubicación</dt>
        <dd>{ubicacionesDe(movimiento)}</dd>
        <dt>Fecha</dt>
        <dd>{fechaLegible(movimiento.fecha)} · {movimiento.usuario.nombre}</dd>
      </dl>

      {hecho ? (
        <div className="space-y-4">
          <Aviso tono="exito" rol="status">
            Listo: se creó el ajuste y el stock quedó corregido. El movimiento original se conserva en el historial.
          </Aviso>
          <p className="text-tinta-suave">Si la cantidad era otra, ahora registra el movimiento correcto.</p>
          <div className="flex flex-wrap justify-end gap-3">
            <button type="button" className={botonSecundario} onClick={onCerrar}>
              Cerrar
            </button>
            <Link to="/movimientos/nuevo" className={enlacePrimario}>
              Registrar el movimiento correcto
            </Link>
          </div>
        </div>
      ) : (
        <form onSubmit={enviar} className="space-y-4" aria-label="Corregir movimiento">
          <Aviso tono="info">
            El ajuste es siempre <strong>total</strong>: deshace el movimiento completo y no se puede cambiar solo la cantidad. Para cambiar una cantidad (&quot;eran 8, no 10&quot;),
            crea este ajuste total y luego registra un movimiento nuevo con la cantidad correcta.
          </Aviso>
          <label className="block">
            <span className={etiqueta}>Motivo de la corrección (mínimo {MIN_MOTIVO} caracteres)</span>
            <textarea className={areaTexto} rows={3} value={motivo} onChange={(e) => setMotivo(e.target.value)} required minLength={MIN_MOTIVO} autoFocus />
          </label>
          {error && <Aviso tono="error" rol="alert">{error}</Aviso>}
          <div className="flex flex-wrap justify-end gap-3">
            <button type="button" className={botonSecundario} onClick={onCerrar} disabled={corregir.isPending}>
              Cancelar
            </button>
            <button type="submit" className={botonPrimario} disabled={!valido || corregir.isPending}>
              {corregir.isPending ? 'Corrigiendo…' : 'Crear ajuste total'}
            </button>
          </div>
        </form>
      )}
    </Modal>
  )
}
