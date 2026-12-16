import type { Usuario } from '../../api/tipos'
import { botonPeligro, botonPrimario, botonSecundario } from '../ui/estilos'
import { Modal } from '../ui/Modal'

export function ConfirmarEstado({ usuario, onConfirmar, onCancelar }: { usuario: Usuario; onConfirmar: () => void; onCancelar: () => void }) {
  const accion = usuario.activo ? 'Desactivar' : 'Activar'
  return (
    <Modal titulo={`${accion} usuario`} rol="alertdialog" nombre="Confirmar cambio de estado" onCerrar={onCancelar}>
      <div className="space-y-1">
        <p>¿{accion} al usuario <strong>{usuario.username}</strong>?</p>
        <p className="text-tinta-suave">{usuario.activo ? 'No podrá iniciar sesión hasta que lo actives de nuevo.' : 'Podrá volver a iniciar sesión.'}</p>
      </div>
      <div className="flex flex-wrap justify-end gap-3">
        <button type="button" className={botonSecundario} onClick={onCancelar}>
          Cancelar
        </button>
        <button type="button" className={usuario.activo ? botonPeligro : botonPrimario} onClick={onConfirmar}>
          Confirmar
        </button>
      </div>
    </Modal>
  )
}
