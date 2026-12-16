import { useState, type FormEvent } from 'react'
import type { Rol, Usuario } from '../../api/tipos'
import { useActualizarUsuario, useCrearUsuario } from '../../api/usuarios'
import { useAuth } from '../../auth/contexto'
import { ETIQUETA_ROL } from '../../auth/permissions'
import { ROLES, mensajeError } from './utils'
import { Aviso } from '../ui/Aviso'
import { botonPrimario, botonSecundario, campo, etiqueta } from '../ui/estilos'
import { Modal } from '../ui/Modal'

export function FormUsuario({ editando, onCerrar }: { editando: Usuario | null; onCerrar: () => void }) {
  const crear = useCrearUsuario()
  const actualizar = useActualizarUsuario()
  const { usuario: yo, refrescar } = useAuth()
  const [username, setUsername] = useState('')
  const [nombre, setNombre] = useState(editando?.nombre ?? '')
  const [password, setPassword] = useState('')
  const [rol, setRol] = useState<Rol>(editando?.rol ?? 'operario')
  const [error, setError] = useState<string | null>(null)

  // Mientras guarda no se puede cerrar: un error posterior quedaría sin dónde mostrarse.
  const guardando = crear.isPending || actualizar.isPending

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      if (editando) {
        await actualizar.mutateAsync({ id: editando.id, cambios: { nombre, rol } })
        if (editando.id === yo?.id) await refrescar()
      } else {
        await crear.mutateAsync({ username, nombre, password, rol })
      }
      onCerrar()
    } catch (err) {
      setError(mensajeError(err))
    }
  }

  return (
    <Modal titulo={editando ? `Editar ${editando.username}` : 'Nuevo usuario'} onCerrar={guardando ? undefined : onCerrar}>
      <form onSubmit={enviar} className="space-y-4" aria-label="Formulario de usuario">
        {!editando && (
          <label className="block">
            <span className={etiqueta}>Usuario (3 a 50: letras minúsculas, números, . _ -)</span>
            <input className={campo} value={username} onChange={(e) => setUsername(e.target.value)} minLength={3} maxLength={50} pattern="[a-z0-9._\-]+" title="Solo minúsculas, números, punto, guion y guion bajo" required />
          </label>
        )}
        <label className="block">
          <span className={etiqueta}>Nombre</span>
          <input className={campo} value={nombre} onChange={(e) => setNombre(e.target.value)} required />
        </label>
        {!editando && (
          <label className="block">
            <span className={etiqueta}>Contraseña (8 a 72 caracteres)</span>
            <input type="password" className={campo} value={password} onChange={(e) => setPassword(e.target.value)} minLength={8} maxLength={72} autoComplete="new-password" required />
          </label>
        )}
        <label className="block">
          <span className={etiqueta}>Rol</span>
          <select className={campo} value={rol} onChange={(e) => setRol(e.target.value as Rol)}>
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {ETIQUETA_ROL[r]}
              </option>
            ))}
          </select>
        </label>
        {error && <Aviso tono="error" rol="alert">{error}</Aviso>}
        <div className="flex flex-wrap justify-end gap-3 pt-1">
          <button type="button" className={botonSecundario} disabled={guardando} onClick={onCerrar}>
            Cancelar
          </button>
          <button type="submit" className={botonPrimario} disabled={guardando}>
            Guardar
          </button>
        </div>
      </form>
    </Modal>
  )
}
