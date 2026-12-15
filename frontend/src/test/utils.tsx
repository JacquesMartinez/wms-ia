import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import App from '../App'
import { AuthProvider } from '../auth/AuthContext'
import type { Rol, Usuario } from '../api/tipos'

export function usuario(rol: Rol = 'admin', extra: Partial<Usuario> = {}): Usuario {
  return { id: 1, username: 'admin', nombre: 'Administrador', rol, activo: true, creado_en: '2026-12-01T10:00:00Z', ...extra }
}

export function iniciarSesion(u: Usuario) {
  localStorage.setItem('wms_token', 'tok')
  localStorage.setItem('wms_usuario', JSON.stringify(u))
}

export function renderApp(ruta: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[ruta]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

type Manejador = (url: string, init?: RequestInit) => Response | Promise<Response> | undefined

/** Mock de fetch: el primer manejador que devuelva una Response gana; si no, 404. */
export function mockFetch(...manejadores: Manejador[]) {
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    for (const m of manejadores) {
      const r = await m(url, init)
      if (r) return r
    }
    return Response.json({ detail: 'No encontrado' }, { status: 404 })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}
