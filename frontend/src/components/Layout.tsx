import { Link, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/contexto'
import { ETIQUETA_ROL, puede } from '../auth/permissions'

export function Layout() {
  const { usuario, logout } = useAuth()
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-slate-200 bg-white px-6 py-2">
        <h1 className="text-lg font-semibold">WMS IA</h1>
        <nav className="order-last flex w-full flex-wrap gap-1" aria-label="Principal">
          <Link to="/" className="rounded-lg px-3 py-3 hover:bg-slate-100">
            Dashboard
          </Link>
          {puede(usuario?.rol, 'disponibilidad') && (
            <Link to="/disponibilidad" className="rounded-lg px-3 py-3 hover:bg-slate-100">
              Disponibilidad
            </Link>
          )}
          {puede(usuario?.rol, 'movimientos') && (
            <Link to="/movimientos/nuevo" className="rounded-lg px-3 py-3 hover:bg-slate-100">
              Registrar movimiento
            </Link>
          )}
          {puede(usuario?.rol, 'historial') && (
            <Link to="/historial" className="rounded-lg px-3 py-3 hover:bg-slate-100">
              Historial
            </Link>
          )}
          {puede(usuario?.rol, 'reportes') && (
            <Link to="/reportes" className="rounded-lg px-3 py-3 hover:bg-slate-100">
              Reportes
            </Link>
          )}
          <Link to="/asistente" className="rounded-lg px-3 py-3 hover:bg-slate-100">
            Asistente IA
          </Link>
          {puede(usuario?.rol, 'almacen3d') && (
            <Link to="/almacen/3d" className="rounded-lg px-3 py-3 hover:bg-slate-100">
              Almacén 3D
            </Link>
          )}
          {puede(usuario?.rol, 'revision3d') && (
            <Link to="/almacen/revision" className="rounded-lg px-3 py-3 hover:bg-slate-100">
              Revisión del modelo 3D
            </Link>
          )}
          {puede(usuario?.rol, 'usuarios') && (
            <Link to="/usuarios" className="rounded-lg px-3 py-3 hover:bg-slate-100">
              Usuarios
            </Link>
          )}
        </nav>
        {usuario && (
          <div className="ml-auto flex items-center gap-3">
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
