import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

function renderEn(ruta: string) {
  const cliente = new QueryClient()
  return render(
    <QueryClientProvider client={cliente}>
      <MemoryRouter initialEntries={[ruta]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function mockFetch(respuesta: Response | Error) {
  const fn = vi.fn(() =>
    respuesta instanceof Error ? Promise.reject(respuesta) : Promise.resolve(respuesta),
  )
  vi.stubGlobal('fetch', fn)
  return fn
}

describe('App', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('muestra el inicio y el estado de la API en /', async () => {
    const fetchMock = mockFetch(Response.json({ status: 'ok' }))
    renderEn('/')
    expect(screen.getByText('WMS IA')).toBeInTheDocument()
    expect(screen.getByText(/Bienvenido/)).toBeInTheDocument()
    expect(screen.getByText('API: cargando...')).toBeInTheDocument()
    expect(await screen.findByText('API: ok')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/health', expect.anything())
  })

  it('muestra un error si la API no responde', async () => {
    mockFetch(new Error('sin red'))
    renderEn('/')
    expect(await screen.findByText('API: error de conexión')).toBeInTheDocument()
  })

  it('muestra un error si la API responde con un código HTTP de error', async () => {
    mockFetch(Response.json({ detail: 'Servicio no disponible' }, { status: 503 }))
    renderEn('/')
    expect(await screen.findByText('API: error de conexión')).toBeInTheDocument()
  })

  it('muestra la página de no encontrado en rutas desconocidas', () => {
    mockFetch(Response.json({ status: 'ok' }))
    renderEn('/no-existe')
    expect(screen.getByText('La página no existe.')).toBeInTheDocument()
  })
})
