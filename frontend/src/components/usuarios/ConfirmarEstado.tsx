import type { Usuario } from '../../api/tipos'
import { botonPrimario, botonSecundario } from './estilos'

export function ConfirmarEstado({ usuario, onConfirmar, onCancelar }: { usuario: Usuario; onConfirmar: () => void; onCancelar: () => void }) {
  return (
    <div role="alertdialog" aria-label="Confirmar cambio de estado" className="space-y-3 rounded-xl border border-amber-300 bg-amber-50 p-4">
      <p>
        {usuario.activo ? '¿Desactivar' : '¿Activar'} al usuario <strong>{usuario.username}</strong>?
      </p>
      <div className="flex gap-2">
        <button type="button" className={botonPrimario} onClick={onConfirmar}>
          Confirmar
        </button>
        <button type="button" className={botonSecundario} onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </div>
  )
}
