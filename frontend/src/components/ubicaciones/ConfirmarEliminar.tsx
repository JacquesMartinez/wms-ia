import { useEliminarUbicacion } from '../../api/ubicaciones'
import { mensajeError } from '../comun/mensajes'
import { Aviso } from '../ui/Aviso'
import { botonPeligro, botonSecundario } from '../ui/estilos'
import { Modal } from '../ui/Modal'
import type { Objetivo } from './utils'

export function ConfirmarEliminar({ objetivo: o, onCerrar }: { objetivo: Objetivo; onCerrar: () => void }) {
  const eliminar = useEliminarUbicacion()
  return (
    <Modal titulo={`Eliminar ${o.nombre}`} rol="alertdialog" nombre="Confirmar eliminación" onCerrar={eliminar.isPending ? undefined : onCerrar}>
      <p>{o.contiene ? `No se puede eliminar ${o.nombre} porque contiene ${o.contiene}. Elimina primero su contenido.` : `¿Eliminar ${o.nombre}? Esta acción no se puede deshacer.`}</p>
      {eliminar.isError && <Aviso tono="error" rol="alert">{mensajeError(eliminar.error)}</Aviso>}
      <div className="flex flex-wrap justify-end gap-3">
        <button type="button" className={botonSecundario} disabled={eliminar.isPending} onClick={onCerrar}>
          {o.contiene ? 'Cerrar' : 'Cancelar'}
        </button>
        {!o.contiene && (
          <button type="button" className={botonPeligro} disabled={eliminar.isPending} onClick={() => eliminar.mutate({ recurso: o.recurso, id: o.id }, { onSuccess: onCerrar })}>
            Eliminar
          </button>
        )}
      </div>
    </Modal>
  )
}
