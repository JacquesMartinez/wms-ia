import { useState } from 'react'
import type { Rol, Usuario } from '../api/tipos'
import { useActualizarUsuario, useUsuarios, type FiltrosUsuarios } from '../api/usuarios'
import { ETIQUETA_ROL } from '../auth/permissions'
import { ConfirmarEstado } from '../components/usuarios/ConfirmarEstado'
import { botonPrimario, campo } from '../components/usuarios/estilos'
import { FormUsuario } from '../components/usuarios/FormUsuario'
import { mensajeError, ROLES } from '../components/usuarios/utils'
import { Paginacion } from '../components/usuarios/Paginacion'
import { TablaUsuarios } from '../components/usuarios/TablaUsuarios'

const TAMANO = 10

export function UsuariosPage() {
  const [filtros, setFiltros] = useState<FiltrosUsuarios>({ rol: '', activo: '', pagina: 1, tamano: TAMANO })
  const [formAbierto, setFormAbierto] = useState(false)
  const [editando, setEditando] = useState<Usuario | null>(null)
  const [aConfirmar, setAConfirmar] = useState<Usuario | null>(null)
  const [errorAccion, setErrorAccion] = useState<string | null>(null)
  const { data, isPending, isError, error } = useUsuarios(filtros)
  const actualizar = useActualizarUsuario()

  const cambiar = (c: Partial<FiltrosUsuarios>) => setFiltros((f) => ({ ...f, pagina: 1, ...c }))

  async function confirmarCambioActivo() {
    if (!aConfirmar) return
    setErrorAccion(null)
    try {
      await actualizar.mutateAsync({ id: aConfirmar.id, cambios: { activo: !aConfirmar.activo } })
    } catch (err) {
      setErrorAccion(mensajeError(err))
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
        <button type="button" className={botonPrimario} onClick={() => { setEditando(null); setFormAbierto(true) }}>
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
      {aConfirmar && <ConfirmarEstado usuario={aConfirmar} onConfirmar={confirmarCambioActivo} onCancelar={() => setAConfirmar(null)} />}

      {isPending && <p role="status">Cargando usuarios...</p>}
      {isError && (
        <p role="alert" className="text-red-600">
          {mensajeError(error)}
        </p>
      )}
      {data && data.items.length === 0 && <p className="text-slate-500">No hay usuarios con esos filtros.</p>}
      {data && data.items.length > 0 && (
        <TablaUsuarios usuarios={data.items} onEditar={(u) => { setEditando(u); setFormAbierto(true) }} onCambiarEstado={setAConfirmar} />
      )}
      {data && <Paginacion pagina={data.pagina} total={data.total} tamano={data.tamano} onCambiar={(p) => setFiltros((f) => ({ ...f, pagina: p }))} />}
    </section>
  )
}
