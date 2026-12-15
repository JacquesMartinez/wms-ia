import { Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { InicioPage } from './pages/InicioPage'
import { NoEncontradoPage } from './pages/NoEncontradoPage'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<InicioPage />} />
        <Route path="*" element={<NoEncontradoPage />} />
      </Route>
    </Routes>
  )
}
