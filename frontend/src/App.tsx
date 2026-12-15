import { Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { RutaProtegida } from './components/RutaProtegida'
import { DashboardPage } from './pages/DashboardPage'
import { LoginPage } from './pages/LoginPage'
import { NoEncontradoPage } from './pages/NoEncontradoPage'
import { UsuariosPage } from './pages/UsuariosPage'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RutaProtegida />}>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route element={<RutaProtegida permiso="usuarios" />}>
            <Route path="usuarios" element={<UsuariosPage />} />
          </Route>
          <Route path="*" element={<NoEncontradoPage />} />
        </Route>
      </Route>
    </Routes>
  )
}
