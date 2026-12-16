import { UserPlus, Users } from 'lucide-react'
import { useState } from 'react'
import type { Rol, Usuario } from '../api/tipos'
import { useActualizarUsuario, useUsuarios, type FiltrosUsuarios } from '../api/usuarios'
import { ETIQUETA_ROL } from '../auth/permissions'
import { ConfirmarEstado } from '../components/usuarios/ConfirmarEstado'
import { FormUsuario } from '../components/usuarios/FormUsuario'
import { mensajeError, ROLES } from '../components/usuarios/utils'
import { Paginacion } from '../components/usuarios/Paginacion'
import { TablaUsuarios } from '../components/usuarios/TablaUsuarios'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando, Vacio } from '../components/ui/Estados'
import { botonPrimario, campo, etiqueta } from '../components/ui/estilos'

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
    <section className="space-y-6">
      <EncabezadoPagina
        titulo="Usuarios"
        descripcion="Quién entra al sistema y qué puede hacer."
        acciones={(
          <button type="button" className={botonPrimario} onClick={() => { setEditando(null); setFormAbierto(true) }}>
            <UserPlus aria-hidden="true" className="size-5" />
            Nuevo usuario
          </button>
        )}
      />
      <div className="grid max-w-md grid-cols-2 gap-3">
        <label className={etiqueta}>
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
        <label className={etiqueta}>
          Estado
          <select className={campo} value={filtros.activo} onChange={(e) => cambiar({ activo: e.target.value as FiltrosUsuarios['activo'] })}>
            <option value="">Todos</option>
            <option value="true">Activos</option>
            <option value="false">Inactivos</option>
          </select>
        </label>
      </div>

      {formAbierto && (
        <FormUsuario key={editando?.id ?? 'nuevo'} editando={editando} onCerrar={() => { setFormAbierto(false); setEditando(null) }} />
      )}
      {errorAccion && <Aviso tono="error" rol="alert">{errorAccion}</Aviso>}
      {aConfirmar && <ConfirmarEstado usuario={aConfirmar} onConfirmar={confirmarCambioActivo} onCancelar={() => setAConfirmar(null)} />}

      {isPending && <Cargando>Cargando usuarios...</Cargando>}
      {isError && <Aviso tono="error" rol="alert">{mensajeError(error)}</Aviso>}
      {data && data.items.length === 0 && <Vacio Icono={Users}>No hay usuarios con esos filtros.</Vacio>}
      {data && data.items.length > 0 && (
        <TablaUsuarios usuarios={data.items} onEditar={(u) => { setEditando(u); setFormAbierto(true) }} onCambiarEstado={setAConfirmar} />
      )}
      {data && <Paginacion pagina={data.pagina} total={data.total} tamano={data.tamano} onCambiar={(p) => setFiltros((f) => ({ ...f, pagina: p }))} />}
    </section>
  )
}
