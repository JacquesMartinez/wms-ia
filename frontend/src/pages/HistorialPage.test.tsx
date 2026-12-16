import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { MovimientoHistorial } from '../api/historial'
import type { Rol } from '../api/tipos'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

const PROD = { id: 1, sku: 'AUT-001', nombre: 'Filtro de aceite universal' }
const NIVEL = { id: 1, ruta: 'Zona A › Pasillo P1 › Estante E1 › Nivel 1' }
const USR = { id: 3, username: 'operario', nombre: 'Operario Demo' }

function mov(id: number, extra: Partial<MovimientoHistorial> = {}): MovimientoHistorial {
  return {
    id, tipo: 'ENTRADA', producto: PROD, cantidad: 10, origen: null, destino: NIVEL, usuario: USR,
    fecha: '2026-12-16T16:00:00Z', movimiento_ref_id: null, motivo: null, sugerencia_id: null, ajustado_por_id: null, ...extra,
  }
}

const ITEMS = [
  mov(30, { tipo: 'AJUSTE', movimiento_ref_id: 29, motivo: 'reversa', origen: NIVEL, destino: null }),
  mov(29, { ajustado_por_id: 30 }),
  mov(28),
]
const pagina = (items = ITEMS) => Response.json({ items, total: items.length, pagina: 1, tamano: 15 })

const historial = (r: () => Response = pagina) =>
  mockFetch((url, init) => (url.includes('/movimientos') && !init?.method ? r() : undefined))

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('HistorialPage', () => {
  it.each<Rol>(['operario', 'consulta'])('el rol %s ve el historial sin botones de corrección', async (rol) => {
    iniciarSesion(usuario(rol))
    historial()
    renderApp('/historial')
    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(screen.getAllByText('ENTRADA').length).toBeGreaterThan(0)
    expect(screen.queryByRole('button', { name: /Corregir/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('columnheader', { name: 'Acción' })).not.toBeInTheDocument()
  })

  it.each<Rol>(['admin', 'supervisor'])('el rol %s ve Corregir solo donde corresponde', async (rol) => {
    iniciarSesion(usuario(rol))
    historial()
    renderApp('/historial')
    await screen.findByRole('table')
    // #28 corregible; #29 ya ajustado (deshabilitado y explicado); #30 es AJUSTE (sin botón).
    expect(screen.getByRole('button', { name: 'Corregir movimiento 28' })).toBeEnabled()
    const deshabilitado = screen.getByRole('button', { name: 'Corregir', description: /Ya corregido por el ajuste #30/ })
    expect(deshabilitado).toBeDisabled()
    expect(screen.getAllByRole('button', { name: /Corregir/ })).toHaveLength(2)
  })

  it('corrige: muestra la ayuda, exige motivo, envía el POST, refresca y ofrece registrar el correcto', async () => {
    iniciarSesion(usuario('supervisor'))
    let lecturas = 0
    const f = mockFetch(
      (url, init) => (url.includes('/movimientos/28/corregir') && init?.method === 'POST' ? Response.json(mov(31, { tipo: 'AJUSTE' }), { status: 201 }) : undefined),
      (url, init) => (url.includes('/movimientos') && !init?.method ? (lecturas++, pagina()) : undefined),
    )
    renderApp('/historial')
    fireEvent.click(await screen.findByRole('button', { name: 'Corregir movimiento 28' }))
    const dialogo = screen.getByRole('dialog')
    expect(within(dialogo).getByText(/Corregir movimiento #28/)).toBeInTheDocument()
    expect(within(dialogo).getByText(/eran 8, no 10/)).toBeInTheDocument()
    const enviar = within(dialogo).getByRole('button', { name: 'Crear ajuste total' })
    expect(enviar).toBeDisabled()
    fireEvent.change(within(dialogo).getByLabelText(/Motivo/), { target: { value: 'ab' } })
    expect(enviar).toBeDisabled()
    fireEvent.change(within(dialogo).getByLabelText(/Motivo/), { target: { value: 'eran 8, no 10' } })
    fireEvent.click(enviar)
    expect(await within(dialogo).findByRole('status')).toHaveTextContent('el stock quedó corregido')
    const post = f.mock.calls.find((c) => c[1]?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ motivo: 'eran 8, no 10' })
    await waitFor(() => expect(lecturas).toBeGreaterThan(1))
    expect(within(dialogo).getByRole('link', { name: 'Registrar el movimiento correcto' })).toHaveAttribute('href', '/movimientos/nuevo')
  })

  it.each([
    [400, 'No se puede ajustar un movimiento de tipo AJUSTE', 'No se puede ajustar un movimiento de tipo AJUSTE'],
    [403, 'Forbidden', 'No tienes permiso para realizar esta acción.'],
    [409, 'El movimiento ya fue ajustado por el movimiento 30', 'El movimiento ya fue ajustado por el movimiento 30'],
  ])('muestra el error %i en español sin cerrar el diálogo', async (status, detail, esperado) => {
    iniciarSesion(usuario('admin'))
    mockFetch(
      (url, init) => (init?.method === 'POST' && url.includes('/corregir') ? Response.json({ detail }, { status }) : undefined),
      (url, init) => (url.includes('/movimientos') && !init?.method ? pagina() : undefined),
    )
    renderApp('/historial')
    fireEvent.click(await screen.findByRole('button', { name: 'Corregir movimiento 28' }))
    const dialogo = screen.getByRole('dialog')
    fireEvent.change(within(dialogo).getByLabelText(/Motivo/), { target: { value: 'por error' } })
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Crear ajuste total' }))
    expect(await within(dialogo).findByRole('alert')).toHaveTextContent(esperado)
  })

  it('muestra el 422 del motivo con el campo en español', async () => {
    iniciarSesion(usuario('admin'))
    mockFetch(
      (_url, init) => (init?.method === 'POST' ? Response.json({ detail: 'Datos inválidos', errores: [{ campo: 'motivo', mensaje: 'El motivo debe tener al menos 3 caracteres' }] }, { status: 422 }) : undefined),
      (url, init) => (url.includes('/movimientos') && !init?.method ? pagina() : undefined),
    )
    renderApp('/historial')
    fireEvent.click(await screen.findByRole('button', { name: 'Corregir movimiento 28' }))
    fireEvent.change(screen.getByLabelText(/Motivo/), { target: { value: 'abc' } })
    fireEvent.click(screen.getByRole('button', { name: 'Crear ajuste total' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('motivo: El motivo debe tener al menos 3 caracteres')
  })

  it('filtra por tipo y fechas en la consulta', async () => {
    iniciarSesion(usuario('consulta'))
    const f = historial()
    renderApp('/historial')
    await screen.findByRole('table')
    fireEvent.change(screen.getByLabelText('Tipo'), { target: { value: 'SALIDA' } })
    fireEvent.change(screen.getByLabelText('Desde'), { target: { value: '2026-12-01' } })
    fireEvent.change(screen.getByLabelText('Hasta'), { target: { value: '2026-12-10' } })
    await waitFor(() => {
      const url = f.mock.calls.map((c) => String(c[0])).find((u) => u.includes('tipo=SALIDA') && u.includes('desde=') && u.includes('hasta='))
      expect(url).toBeDefined()
    })
  })

  it('un año de 5 dígitos en la fecha no rompe la pantalla ni se envía', async () => {
    iniciarSesion(usuario('consulta'))
    const f = historial()
    renderApp('/historial')
    await screen.findByRole('table')
    fireEvent.change(screen.getByLabelText('Hasta'), { target: { value: '20266-12-16' } })
    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(f.mock.calls.some((c) => String(c[0]).includes('hasta='))).toBe(false)
  })

  it('avisa si "Desde" es posterior a "Hasta" sin pedir esas fechas', async () => {
    iniciarSesion(usuario('consulta'))
    const f = historial()
    renderApp('/historial')
    await screen.findByRole('table')
    fireEvent.change(screen.getByLabelText('Desde'), { target: { value: '2026-12-10' } })
    fireEvent.change(screen.getByLabelText('Hasta'), { target: { value: '2026-12-01' } })
    expect(await screen.findByRole('alert')).toHaveTextContent('"Desde" no puede ser posterior')
    // Nunca se pide el rango invertido (el backend lo rechazaría con 422).
    expect(f.mock.calls.some((c) => String(c[0]).includes('desde=') && String(c[0]).includes('hasta='))).toBe(false)
  })

  it('estado vacío, con filtros y sin ellos', async () => {
    iniciarSesion(usuario('operario'))
    historial(() => pagina([]))
    renderApp('/historial')
    expect(await screen.findByText('Aún no hay movimientos registrados.')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Tipo'), { target: { value: 'SALIDA' } })
    expect(await screen.findByText('No hay movimientos con esos filtros.')).toBeInTheDocument()
  })

  it('muestra el error al cargar', async () => {
    iniciarSesion(usuario('operario'))
    historial(() => Response.json({ detail: 'Falló la BD' }, { status: 500 }))
    renderApp('/historial')
    expect(await screen.findByRole('alert')).toHaveTextContent('Falló la BD')
  })
})
