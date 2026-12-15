import type { Usuario } from '../../api/tipos'
import { ETIQUETA_ROL } from '../../auth/permissions'
import { botonSecundario } from './estilos'

export function TablaUsuarios({ usuarios, onEditar, onCambiarEstado }: { usuarios: Usuario[]; onEditar: (u: Usuario) => void; onCambiarEstado: (u: Usuario) => void }) {
  return (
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
          {usuarios.map((u) => (
            <tr key={u.id} className="border-b border-slate-100">
              <td className="p-3">{u.username}</td>
              <td className="p-3">{u.nombre}</td>
              <td className="p-3">{ETIQUETA_ROL[u.rol]}</td>
              <td className="p-3">{u.activo ? 'Sí' : 'No'}</td>
              <td className="p-3">{new Date(u.creado_en).toLocaleDateString('es')}</td>
              <td className="flex gap-2 p-3">
                <button type="button" className={botonSecundario} aria-label={`Editar ${u.username}`} onClick={() => onEditar(u)}>
                  Editar
                </button>
                <button type="button" className={botonSecundario} aria-label={`${u.activo ? 'Desactivar' : 'Activar'} ${u.username}`} onClick={() => onCambiarEstado(u)}>
                  {u.activo ? 'Desactivar' : 'Activar'}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
