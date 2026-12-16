import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Rol } from '../api/tipos'
import type { StockProductoBuscado } from '../api/stock'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

const FILTRO: StockProductoBuscado = {
  producto: { id: 1, sku: 'AUT-001', nombre: 'Filtro de aceite universal' },
  total: 459,
  sin_stock: false,
  ubicaciones: [
    { nivel_id: 1, zona: 'A', pasillo: 'P1', estante: 'E1', nivel: 1, ruta: 'Zona A › Pasillo P1 › Estante E1 › Nivel 1', cantidad: 76 },
    { nivel_id: 15, zona: 'A', pasillo: 'P2', estante: 'E2', nivel: 3, ruta: 'Zona A › Pasillo P2 › Estante E2 › Nivel 3', cantidad: 383 },
  ],
}
const VACIO: StockProductoBuscado = { producto: { id: 9, sku: 'NEU-099', nombre: 'Neumático agotado' }, total: 0, sin_stock: true, ubicaciones: [] }

const responder = (r: StockProductoBuscado[] | Response) =>
  mockFetch((url) => (url.includes('/stock/buscar') ? (r instanceof Response ? r : Response.json(r)) : undefined))

async function buscar(texto: string) {
  fireEvent.change(await screen.findByLabelText(/Buscar producto/), { target: { value: texto } })
}

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('DisponibilidadPage', () => {
  it.each<Rol>(['admin', 'supervisor', 'operario', 'consulta'])('la ve el rol %s y el menú la ofrece', async (rol) => {
    iniciarSesion(usuario(rol))
    responder([])
    renderApp('/disponibilidad')
    expect(await screen.findByRole('heading', { name: 'Disponibilidad' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Disponibilidad' })).toHaveAttribute('href', '/disponibilidad')
  })

  it('busca por nombre y muestra total, cada ubicación completa y "Ver en 3D"', async () => {
    iniciarSesion(usuario('consulta'))
    const f = responder([FILTRO])
    renderApp('/disponibilidad')
    await buscar('filtro')
    const tarjeta = (await screen.findByText(/AUT-001 · Filtro de aceite universal/)).closest('li') as HTMLElement
    expect(within(tarjeta).getByText('459')).toBeInTheDocument()
    expect(within(tarjeta).getByText('Zona A › Pasillo P1 › Estante E1 › Nivel 1')).toBeInTheDocument()
    expect(within(tarjeta).getByText('383')).toBeInTheDocument()
    expect(within(tarjeta).getByRole('link', { name: 'Ver en 3D' })).toHaveAttribute('href', '/almacen/3d?niveles=1,15')
    expect(f.mock.calls.some((c) => String(c[0]).includes('/stock/buscar?q=filtro'))).toBe(true)
    // Solo lectura: ningún botón de acción sobre el stock.
    expect(within(tarjeta).queryByRole('button')).not.toBeInTheDocument()
  })

  it('indica "Sin stock" y no lista ubicaciones', async () => {
    iniciarSesion(usuario('operario'))
    responder([VACIO])
    renderApp('/disponibilidad')
    await buscar('neum')
    expect(await screen.findByText('Sin stock')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Ver en 3D' })).not.toBeInTheDocument()
  })

  it('mientras llega la búsqueda nueva no muestra los resultados de la anterior como si fueran suyos', async () => {
    iniciarSesion(usuario('operario'))
    let responderAceite!: (r: Response) => void
    mockFetch((url) => {
      if (!url.includes('/stock/buscar')) return undefined
      return url.includes('q=filtro') ? Response.json([FILTRO]) : (new Promise<Response>((ok) => { responderAceite = ok }) as unknown as Response)
    })
    renderApp('/disponibilidad')
    await buscar('filtro')
    await screen.findByText(/AUT-001/)
    await buscar('neum')
    await waitFor(() => expect(responderAceite).toBeDefined())
    expect(screen.queryByText(/AUT-001/)).not.toBeInTheDocument()
    expect(screen.queryByText(/No hay productos que coincidan/)).not.toBeInTheDocument()
    expect(screen.getByText('Buscando…')).toBeInTheDocument()
    responderAceite(Response.json([VACIO]))
    expect(await screen.findByText(/NEU-099/)).toBeInTheDocument()
  })

  it('estado inicial y búsqueda sin coincidencias', async () => {
    iniciarSesion(usuario('admin'))
    const f = responder([])
    renderApp('/disponibilidad')
    expect(await screen.findByText(/Escribe al menos 2 letras/)).toBeInTheDocument()
    await buscar('x')
    expect(screen.getByText('Escribe al menos 2 caracteres.')).toBeInTheDocument()
    expect(f).not.toHaveBeenCalledWith(expect.stringContaining('/stock/buscar'), expect.anything())
    await buscar('zzzz')
    expect(await screen.findByText(/No hay productos que coincidan con “zzzz”/)).toBeInTheDocument()
  })

  it('muestra el error del servidor y el 403 en español', async () => {
    iniciarSesion(usuario('supervisor'))
    responder(Response.json({ detail: 'Falló la BD' }, { status: 500 }))
    renderApp('/disponibilidad')
    await buscar('filtro')
    expect(await screen.findByRole('alert')).toHaveTextContent('Falló la BD')
    vi.unstubAllGlobals()
    responder(Response.json({ detail: 'Forbidden' }, { status: 403 }))
    await buscar('filtros')
    expect(await screen.findByText('No tienes permiso para realizar esta acción.')).toBeInTheDocument()
  })
})
