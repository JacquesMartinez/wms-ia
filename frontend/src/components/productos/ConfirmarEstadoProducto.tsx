import { useActualizarProducto, type Producto } from '../../api/productos'
import { mensajeError } from '../comun/mensajes'
import { num } from '../dashboard/utils'
import { Aviso } from '../ui/Aviso'
import { botonPeligro, botonPrimario, botonSecundario } from '../ui/estilos'
import { Modal } from '../ui/Modal'

/** Baja lógica o reactivación. Con stock no se puede desactivar: se explica antes de intentarlo. */
export function ConfirmarEstadoProducto({ producto: p, onCerrar }: { producto: Producto; onCerrar: () => void }) {
  const actualizar = useActualizarProducto()
  const accion = p.activo ? 'Desactivar' : 'Activar'
  const conStock = p.activo && p.stock_total > 0
  return (
    <Modal titulo={`${accion} producto`} rol="alertdialog" nombre="Confirmar cambio de estado" onCerrar={actualizar.isPending ? undefined : onCerrar}>
      <div className="space-y-1">
        <p><strong>{p.sku} · {p.nombre}</strong></p>
        <p className="text-tinta-suave">
          {conStock && `No se puede desactivar porque aún hay ${num(p.stock_total)} en stock (${p.unidad_medida}). Registra la salida primero.`}
          {p.activo && !conStock && 'Dejará de aparecer al registrar movimientos y al buscar. Su historial se conserva y puedes activarlo de nuevo.'}
          {!p.activo && 'Volverá a aparecer al registrar movimientos y al buscar.'}
        </p>
      </div>
      {actualizar.isError && <Aviso tono="error" rol="alert">{mensajeError(actualizar.error)}</Aviso>}
      <div className="flex flex-wrap justify-end gap-3">
        <button type="button" className={botonSecundario} disabled={actualizar.isPending} onClick={onCerrar}>
          {conStock ? 'Cerrar' : 'Cancelar'}
        </button>
        {!conStock && (
          <button
            type="button"
            className={p.activo ? botonPeligro : botonPrimario}
            disabled={actualizar.isPending}
            onClick={() => actualizar.mutate({ id: p.id, cambios: { activo: !p.activo } }, { onSuccess: onCerrar })}
          >
            {accion}
          </button>
        )}
      </div>
    </Modal>
  )
}
