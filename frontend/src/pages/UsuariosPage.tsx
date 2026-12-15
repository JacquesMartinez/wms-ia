import { useState, type FormEvent } from 'react'
import { ApiError } from '../api/cliente'
import type { Rol, Usuario } from '../api/tipos'
import {
  useActualizarUsuario,
  useCrearUsuario,
  useUsuarios,
  type FiltrosUsuarios,
} from '../api/usuarios'
import { ETIQUETA_ROL } from '../auth/permissions'

const ROLES: Rol[] = ['admin', 'supervisor', 'operario', 'consulta']
const TAMANO = 10
const campo = 'mt-1 w-full rounded-lg border border-slate-300 px-3 py-3'
const boton = 'rounded-lg px-4 py-3 font-medium disabled:opacity-60'

function mensaje(err: unknown): string {
  return err instanceof ApiError ? err.message : 'No se pudo conectar con el servidor'
}

function FormUsuario({ editando, onCerrar }: { editando: Usuario | null; onCerrar: () => void }) {
  const crear = useCrearUsuario()
  const actualizar = useActualizarUsuario()
  const [username, setUsername] = useState('')
  const [nombre, setNombre] = useState(editando?.nombre ?? '')
  const [password, setPassword] = useState('')
  const [rol, setRol] = useState<Rol>(editando?.rol ?? 'operario')
  const [error, setError] = useState<string | null>(null)

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      if (editando) {
        await actualizar.mutateAsync({ id: editando.id, cambios: { nombre, rol } })
      } else {
        await crear.mutateAsync({ username, nombre, password, rol })
      }
      onCerrar()
    } catch (err) {
      setError(mensaje(err))
    }
  }

  return (
    <form onSubmit={enviar} className="space-y-3 rounded-xl bg-white p-4 shadow" aria-label="Formulario de usuario">
      <h3 className="text-lg font-semibold">{editando ? `Editar ${editando.username}` : 'Nuevo usuario'}</h3>
      {!editando && (
        <label className="block">
          <span className="text-sm font-medium">Usuario</span>
          <input className={campo} value={username} onChange={(e) => setUsername(e.target.value)} minLength={3} maxLength={50} required />
        </label>
      )}
      <label className="block">
        <span className="text-sm font-medium">Nombre</span>
        <input className={campo} value={nombre} onChange={(e) => setNombre(e.target.value)} required />
      </label>
      {!editando && (
        <label className="block">
          <span className="text-sm font-medium">Contraseña (8 a 72 caracteres)</span>
          <input type="password" className={campo} value={password} onChange={(e) => setPassword(e.target.value)} minLength={8} maxLength={72} autoComplete="new-password" required />
        </label>
      )}
      <label className="block">
        <span className="text-sm font-medium">Rol</span>
        <select className={campo} value={rol} onChange={(e) => setRol(e.target.value as Rol)}>
          {ROLES.map((r) => (
            <option key={r} value={r}>
              {ETIQUETA_ROL[r]}
            </option>
          ))}
        </select>
      </label>
      {error && (
        <p role="alert" className="text-red-600">
          {error}
        </p>
      )}
      <div className="flex gap-2">
        <button type="submit" className={`${boton} bg-blue-700 text-white`} disabled={crear.isPending || actualizar.isPending}>
          Guardar
        </button>
        <button type="button" className={`${boton} border border-slate-300`} onClick={onCerrar}>
          Cancelar
        </button>
      </div>
    </form>
  )
}

export function UsuariosPage() {
  const [filtros, setFiltros] = useState<FiltrosUsuarios>({ rol: '', activo: '', pagina: 1, tamano: TAMANO })
  const [formAbierto, setFormAbierto] = useState(false)
  const [editando, setEditando] = useState<Usuario | null>(null)
  const [aConfirmar, setAConfirmar] = useState<Usuario | null>(null)
  const [errorAccion, setErrorAccion] = useState<string | null>(null)
  const { data, isPending, isError, error } = useUsuarios(filtros)
  const actualizar = useActualizarUsuario()

  const totalPaginas = data ? Math.max(1, Math.ceil(data.total / data.tamano)) : 1
  const cambiar = (c: Partial<FiltrosUsuarios>) => setFiltros((f) => ({ ...f, pagina: 1, ...c }))

  async function confirmarCambioActivo() {
    if (!aConfirmar) return
    setErrorAccion(null)
    try {
      await actualizar.mutateAsync({ id: aConfirmar.id, cambios: { activo: !aConfirmar.activo } })
    } catch (err) {
      setErrorAccion(mensaje(err))
    }
    setAConfirmar(null)
  }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <h2 className="mr-auto text-xl font-semibold">Usuarios</h2>
        <label className="text-sm">
          Rol
          <select className={campo} value={filtros.rol} onChange={(e) => cambiar({ rol: e.target.value as Rol | '' })}>
            <option value="">Todos</option>
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {ETIQUETA_ROL[r]}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          Estado
          <select className={campo} value={filtros.activo} onChange={(e) => cambiar({ activo: e.target.value as FiltrosUsuarios['activo'] })}>
            <option value="">Todos</option>
            <option value="true">Activos</option>
            <option value="false">Inactivos</option>
          </select>
        </label>
        <button type="button" className={`${boton} bg-blue-700 text-white`} onClick={() => { setEditando(null); setFormAbierto(true) }}>
          Nuevo usuario
        </button>
      </div>

      {formAbierto && (
        <FormUsuario key={editando?.id ?? 'nuevo'} editando={editando} onCerrar={() => { setFormAbierto(false); setEditando(null) }} />
      )}

      {errorAccion && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">
          {errorAccion}
        </p>
      )}

      {aConfirmar && (
        <div role="alertdialog" aria-label="Confirmar cambio de estado" className="space-y-3 rounded-xl border border-amber-300 bg-amber-50 p-4">
          <p>
            {aConfirmar.activo ? '¿Desactivar' : '¿Activar'} al usuario <strong>{aConfirmar.username}</strong>?
          </p>
          <div className="flex gap-2">
            <button type="button" className={`${boton} bg-blue-700 text-white`} onClick={confirmarCambioActivo}>
              Confirmar
            </button>
            <button type="button" className={`${boton} border border-slate-300`} onClick={() => setAConfirmar(null)}>
              Cancelar
            </button>
          </div>
        </div>
      )}

      {isPending && <p role="status">Cargando usuarios...</p>}
      {isError && (
        <p role="alert" className="text-red-600">
          {mensaje(error)}
        </p>
      )}
      {data && data.items.length === 0 && <p className="text-slate-500">No hay usuarios con esos filtros.</p>}
      {data && data.items.length > 0 && (
        <div className="overflow-x-auto rounded-xl bg-white shadow">
          <table className="w-full text-left">
            <thead className="border-b border-slate-200 text-sm text-slate-500">
              <tr>
                <th className="p-3">Usuario</th>
                <th className="p-3">Nombre</th>
                <th className="p-3">Rol</th>
                <th className="p-3">Activo</th>
                <th className="p-3">Creado</th>
                <th className="p-3">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((u) => (
                <tr key={u.id} className="border-b border-slate-100">
                  <td className="p-3">{u.username}</td>
                  <td className="p-3">{u.nombre}</td>
                  <td className="p-3">{ETIQUETA_ROL[u.rol]}</td>
                  <td className="p-3">{u.activo ? 'Sí' : 'No'}</td>
                  <td className="p-3">{new Date(u.creado_en).toLocaleDateString('es')}</td>
                  <td className="flex gap-2 p-3">
                    <button type="button" className={`${boton} border border-slate-300`} aria-label={`Editar ${u.username}`} onClick={() => { setEditando(u); setFormAbierto(true) }}>
                      Editar
                    </button>
                    <button type="button" className={`${boton} border border-slate-300`} aria-label={`${u.activo ? 'Desactivar' : 'Activar'} ${u.username}`} onClick={() => setAConfirmar(u)}>
                      {u.activo ? 'Desactivar' : 'Activar'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {data && (
        <div className="flex items-center gap-3">
          <button type="button" className={`${boton} border border-slate-300`} disabled={filtros.pagina <= 1} onClick={() => setFiltros((f) => ({ ...f, pagina: f.pagina - 1 }))}>
            Anterior
          </button>
          <span>
            Página {data.pagina} de {totalPaginas} ({data.total} usuarios)
          </span>
          <button type="button" className={`${boton} border border-slate-300`} disabled={filtros.pagina >= totalPaginas} onClick={() => setFiltros((f) => ({ ...f, pagina: f.pagina + 1 }))}>
            Siguiente
          </button>
        </div>
      )}
    </section>
  )
}
