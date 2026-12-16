import { Link, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/contexto'
import { ETIQUETA_ROL, puede } from '../auth/permissions'

export function Layout() {
  const { usuario, logout } = useAuth()
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="flex flex-wrap items-center gap-4 border-b border-slate-200 bg-white px-6 py-3">
        <h1 className="text-lg font-semibold">WMS IA</h1>
        <nav className="flex flex-1 gap-2" aria-label="Principal">
          <Link to="/" className="rounded-lg px-4 py-3 hover:bg-slate-100">
            Dashboard
          </Link>
          {puede(usuario?.rol, 'movimientos') && (
            <Link to="/movimientos/nuevo" className="rounded-lg px-4 py-3 hover:bg-slate-100">
              Registrar movimiento
            </Link>
          )}
          <Link to="/asistente" className="rounded-lg px-4 py-3 hover:bg-slate-100">
            Asistente IA
          </Link>
          {puede(usuario?.rol, 'almacen3d') && (
            <Link to="/almacen/3d" className="rounded-lg px-4 py-3 hover:bg-slate-100">
              Almacén 3D
            </Link>
          )}
          {puede(usuario?.rol, 'revision3d') && (
            <Link to="/almacen/revision" className="rounded-lg px-4 py-3 hover:bg-slate-100">
              Revisión del modelo 3D
            </Link>
          )}
          {puede(usuario?.rol, 'usuarios') && (
            <Link to="/usuarios" className="rounded-lg px-4 py-3 hover:bg-slate-100">
              Usuarios
            </Link>
          )}
        </nav>
        {usuario && (
          <div className="flex items-center gap-3">
            <span className="text-sm">
              {usuario.nombre} · {ETIQUETA_ROL[usuario.rol]}
            </span>
            <button
              type="button"
              onClick={logout}
              className="rounded-lg border border-slate-300 px-4 py-3 font-medium"
            >
              Cerrar sesión
            </button>
          </div>
        )}
      </header>
      <main className="p-6">
        <Outlet />
      </main>
    </div>
  )
}
