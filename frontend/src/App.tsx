import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { RutaProtegida } from './components/RutaProtegida'
import { Cargando } from './components/ui/Estados'
import { AsistentePage } from './pages/AsistentePage'
import { RegistrarMovimientoPage } from './pages/RegistrarMovimientoPage'
import { RevisionLayoutPage } from './pages/RevisionLayoutPage'
import { DisponibilidadPage } from './pages/DisponibilidadPage'
import { HistorialPage } from './pages/HistorialPage'
import { ReportesPage } from './pages/ReportesPage'
import { LoginPage } from './pages/LoginPage'
import { NoEncontradoPage } from './pages/NoEncontradoPage'
import { ProductosPage } from './pages/ProductosPage'
import { UbicacionesPage } from './pages/UbicacionesPage'
import { UsuariosPage } from './pages/UsuariosPage'

// Carga diferida: Recharts solo se descarga al abrir el Dashboard.
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })))
// Carga diferida: three.js solo se descarga al abrir el almacén 3D (no va en el bundle inicial).
const Almacen3DPage = lazy(() => import('./pages/Almacen3DPage').then((m) => ({ default: m.Almacen3DPage })))

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RutaProtegida />}>
        <Route element={<Layout />}>
          <Route index element={(
              <Suspense fallback={<Cargando>Cargando dashboard...</Cargando>}>
                <DashboardPage />
              </Suspense>
            )} />
          <Route path="asistente" element={<AsistentePage />} />
          <Route element={<RutaProtegida permiso="disponibilidad" />}>
            <Route path="disponibilidad" element={<DisponibilidadPage />} />
          </Route>
          <Route element={<RutaProtegida permiso="historial" />}>
            <Route path="historial" element={<HistorialPage />} />
          </Route>
          <Route element={<RutaProtegida permiso="reportes" />}>
            <Route path="reportes" element={<ReportesPage />} />
          </Route>
          <Route element={<RutaProtegida permiso="movimientos" />}>
            <Route path="movimientos/nuevo" element={<RegistrarMovimientoPage />} />
          </Route>
          <Route element={<RutaProtegida permiso="productos" />}>
            <Route path="productos" element={<ProductosPage />} />
          </Route>
          <Route element={<RutaProtegida permiso="ubicaciones" />}>
            <Route path="ubicaciones" element={<UbicacionesPage />} />
          </Route>
          <Route element={<RutaProtegida permiso="almacen3d" />}>
            <Route path="almacen/3d" element={(
                <Suspense fallback={<Cargando>Cargando el visor 3D…</Cargando>}>
                  <Almacen3DPage />
                </Suspense>
              )} />
          </Route>
          <Route element={<RutaProtegida permiso="revision3d" />}>
            <Route path="almacen/revision" element={<RevisionLayoutPage />} />
          </Route>
          <Route element={<RutaProtegida permiso="usuarios" />}>
            <Route path="usuarios" element={<UsuariosPage />} />
          </Route>
          <Route path="*" element={<NoEncontradoPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
