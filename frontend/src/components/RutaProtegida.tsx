import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/contexto'
import { puede, type Permiso } from '../auth/permissions'
import { AccesoDenegadoPage } from '../pages/AccesoDenegadoPage'

export function RutaProtegida({ permiso }: { permiso?: Permiso }) {
  const { usuario } = useAuth()
  const ubicacion = useLocation()
  if (!usuario) return <Navigate to="/login" replace state={{ desde: ubicacion.pathname }} />
  if (permiso && !puede(usuario.rol, permiso)) return <AccesoDenegadoPage />
  return <Outlet />
}
