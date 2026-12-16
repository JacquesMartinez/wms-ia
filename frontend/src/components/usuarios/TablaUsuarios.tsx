import { Pencil, UserCheck, UserX } from 'lucide-react'
import type { Usuario } from '../../api/tipos'
import { ETIQUETA_ROL } from '../../auth/permissions'
import { iniciales } from '../comun/iniciales'
import { botonSecundario, codigo, panel } from '../ui/estilos'

function Fila({ u, onEditar, onCambiarEstado }: { u: Usuario; onEditar: (u: Usuario) => void; onCambiarEstado: (u: Usuario) => void }) {
  return (
    <tr>
      <td>
        <div className="flex items-center gap-3">
          <span aria-hidden="true" className={`flex size-10 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${u.activo ? 'bg-marca-100 text-marca-800' : 'bg-slate-100 text-slate-600'}`}>
            {iniciales(u.nombre)}
          </span>
          <div>
            <p className="font-medium">{u.nombre}</p>
            <p className={codigo}>{u.username}</p>
          </div>
        </div>
      </td>
      <td>{ETIQUETA_ROL[u.rol]}</td>
      <td>
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true" className={`size-2.5 rounded-full ${u.activo ? 'bg-marca-500' : 'border-2 border-tinta-tenue'}`} />
          {u.activo ? 'Activo' : 'Inactivo'}
        </span>
      </td>
      <td className="text-tinta-suave tabular-nums">{new Date(u.creado_en).toLocaleDateString('es')}</td>
      <td>
        <div className="flex justify-end gap-2">
          <button type="button" className={botonSecundario} aria-label={`Editar ${u.username}`} onClick={() => onEditar(u)}>
            <Pencil aria-hidden="true" className="size-4" />
            Editar
          </button>
          <button type="button" className={`${botonSecundario} min-w-34`} aria-label={`${u.activo ? 'Desactivar' : 'Activar'} ${u.username}`} onClick={() => onCambiarEstado(u)}>
            {u.activo ? <UserX aria-hidden="true" className="size-4" /> : <UserCheck aria-hidden="true" className="size-4" />}
            {u.activo ? 'Desactivar' : 'Activar'}
          </button>
        </div>
      </td>
    </tr>
  )
}

export function TablaUsuarios({ usuarios, onEditar, onCambiarEstado }: { usuarios: Usuario[]; onEditar: (u: Usuario) => void; onCambiarEstado: (u: Usuario) => void }) {
  return (
    <div className={`${panel} overflow-x-auto`}>
      <table className="tabla">
        <thead>
          <tr>
            <th scope="col">Usuario</th>
            <th scope="col">Rol</th>
            <th scope="col">Estado</th>
            <th scope="col">Creado</th>
            <th scope="col" className="num">Acciones</th>
          </tr>
        </thead>
        <tbody>
          {usuarios.map((u) => <Fila key={u.id} u={u} onEditar={onEditar} onCambiarEstado={onCambiarEstado} />)}
        </tbody>
      </table>
    </div>
  )
}
