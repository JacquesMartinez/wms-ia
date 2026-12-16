import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { nombreDeArchivo } from '../api/reportes'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

const DISP = {
  generado_en: '2026-12-16T17:00:00Z',
  filas: [
    { sku: 'ACC-001', nombre: 'Limpiaparabrisas 22 pulgadas', categoria: 'Accesorios', unidad_medida: 'unidad', ubicaciones: [{ ruta: 'Zona B › Pasillo P2 › Estante E1 › Nivel 3', cantidad: 618 }], total: 618 },
    { sku: 'ACC-009', nombre: 'Agotado', categoria: 'Accesorios', unidad_medida: 'unidad', ubicaciones: [], total: 0 },
  ],
}
const REPO = {
  generado_en: '2026-12-16T17:00:00Z',
  factor: 2,
  filas: [{ sku: 'AUT-010', nombre: 'Amortiguador delantero', stock_total: 120, stock_minimo: 195, cantidad_sugerida: 270 }],
}

const reportes = (extra?: (url: string, init?: RequestInit) => Response | undefined) =>
  mockFetch(
    (url, init) => extra?.(url, init),
    (url) => (url.includes('/reportes/disponibilidad') && url.includes('formato=json') ? Response.json(DISP) : undefined),
    (url) => (url.includes('/reportes/reposicion') && url.includes('formato=json') ? Response.json(REPO) : undefined),
  )

beforeEach(() => {
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:x'), revokeObjectURL: vi.fn() }))
})
afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('ReportesPage', () => {
  it('el operario no accede: sin menú y con acceso denegado', async () => {
    iniciarSesion(usuario('operario'))
    const f = reportes()
    renderApp('/reportes')
    expect(await screen.findByText('Acceso denegado')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Reportes' })).not.toBeInTheDocument()
    expect(f.mock.calls.some((c) => String(c[0]).includes('/reportes'))).toBe(false)
  })

  it.each(['admin', 'supervisor', 'consulta'] as const)('el rol %s ve la vista previa y la pestaña de reposición', async (rol) => {
    iniciarSesion(usuario(rol))
    reportes()
    renderApp('/reportes')
    expect(await screen.findByText('Limpiaparabrisas 22 pulgadas')).toBeInTheDocument()
    expect(screen.getByText('Zona B › Pasillo P2 › Estante E1 › Nivel 3:')).toBeInTheDocument()
    expect(screen.getByText('Sin stock')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Reportes' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', { name: 'Reposición' }))
    expect(await screen.findByText('Amortiguador delantero')).toBeInTheDocument()
    expect(screen.getByText('270')).toBeInTheDocument()
  })

  it('descarga con el token y el nombre de Content-Disposition', async () => {
    iniciarSesion(usuario('supervisor'))
    const f = reportes((url) =>
      url.includes('formato=xlsx')
        ? new Response('datos', { headers: { 'Content-Disposition': 'attachment; filename="disponibilidad_20261216.xlsx"', 'Content-Type': 'application/octet-stream' } })
        : undefined,
    )
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    renderApp('/reportes')
    await screen.findByText('Limpiaparabrisas 22 pulgadas')
    fireEvent.click(screen.getByRole('button', { name: 'Descargar Excel' }))
    expect(await screen.findByText('Descargado: disponibilidad_20261216.xlsx')).toBeInTheDocument()
    const llamada = f.mock.calls.find((c) => String(c[0]).includes('formato=xlsx'))
    expect(new Headers(llamada?.[1]?.headers).get('Authorization')).toBe('Bearer tok')
    expect(clic).toHaveBeenCalledTimes(1)
    clic.mockRestore()
  })

  it('muestra el 403 de la descarga en español', async () => {
    iniciarSesion(usuario('consulta'))
    reportes((url) => (url.includes('formato=pdf') ? Response.json({ detail: 'No tiene permisos para realizar esta acción' }, { status: 403 }) : undefined))
    renderApp('/reportes')
    await screen.findByText('Limpiaparabrisas 22 pulgadas')
    fireEvent.click(screen.getByRole('button', { name: 'Descargar PDF' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No tienes permiso para realizar esta acción.')
  })

  it('reposición sin productos bajo el mínimo muestra el mensaje del backend', async () => {
    iniciarSesion(usuario('admin'))
    mockFetch(
      (url) => (url.includes('/reportes/reposicion') ? Response.json({ generado_en: DISP.generado_en, factor: 2, filas: [], mensaje: 'No hay productos para reponer' }) : undefined),
      (url) => (url.includes('/reportes/disponibilidad') ? Response.json(DISP) : undefined),
    )
    renderApp('/reportes')
    fireEvent.click(await screen.findByRole('tab', { name: 'Reposición' }))
    expect(await screen.findByText('No hay productos para reponer')).toBeInTheDocument()
  })

  it('muestra el error de carga de la vista previa', async () => {
    iniciarSesion(usuario('admin'))
    mockFetch((url) => (url.includes('/reportes') ? Response.json({ detail: 'Falló la BD' }, { status: 500 }) : undefined))
    renderApp('/reportes')
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Falló la BD'))
  })

  it('extrae el nombre de archivo de Content-Disposition', () => {
    expect(nombreDeArchivo('attachment; filename="reposicion_20261216.pdf"')).toBe('reposicion_20261216.pdf')
    expect(nombreDeArchivo(null)).toBeNull()
  })
})
