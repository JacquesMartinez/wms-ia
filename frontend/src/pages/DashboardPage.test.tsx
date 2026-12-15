import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ColorOcupacion, Dashboard, Ocupacion } from '../api/dashboard'
import type { Rol } from '../api/tipos'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

function ocup(pct: number, color: ColorOcupacion): Ocupacion {
  return { carga_kg: pct * 10, capacidad_kg: 1000, pct_kg: pct, carga_m3: pct, capacidad_m3: 100, pct_m3: pct, pct, color }
}

function datos(extra: Partial<Dashboard> = {}): Dashboard {
  return {
    ocupacion_general: ocup(69.9, 'verde'),
    ocupacion_por_zona: [
      { zona: { id: 1, codigo: 'A', nombre: 'Zona A' }, ...ocup(70, 'amarillo') },
      { zona: { id: 2, codigo: 'B', nombre: 'Zona B' }, ...ocup(90.1, 'rojo') },
    ],
    bajo_minimo: [{ producto: { id: 5, sku: 'SKU-5', nombre: 'Tornillo' }, stock_total: 4, stock_minimo: 10, faltante: 6 }],
    movimientos_recientes: [
      {
        id: 1, tipo: 'TRASLADO', producto: { id: 5, sku: 'SKU-5', nombre: 'Tornillo' }, cantidad: 3,
        origen: { id: 1, ruta: 'Zona A › Pasillo 1 › Estante 1 › Nivel 1' }, destino: { id: 2, ruta: 'Zona B › Pasillo 1 › Estante 2 › Nivel 1' },
        usuario: { id: 2, username: 'ana', nombre: 'Ana Pérez' }, fecha: '2026-12-15T15:30:00Z',
      },
    ],
    movimientos_hoy: 7,
    generado_en: '2026-12-15T15:31:00Z',
    ...extra,
  }
}

const responder = (d: Dashboard) => mockFetch((url) => (url.includes('/dashboard') ? Response.json(d) : undefined))

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('DashboardPage', () => {
  it.each<Rol>(['admin', 'supervisor', 'operario', 'consulta'])('es la página de inicio de %s', async (rol) => {
    iniciarSesion(usuario(rol))
    responder(datos())
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /nuevo|registrar|editar/i })).not.toBeInTheDocument()
  })

  it('muestra tarjetas con números y color RN-11', async () => {
    iniciarSesion(usuario('consulta'))
    responder(datos())
    renderApp('/')
    const ocupacion = await screen.findByRole('article', { name: 'Ocupación general' })
    expect(ocupacion).toHaveTextContent('69,9 %')
    expect(ocupacion).toHaveAttribute('data-color', 'verde')
    expect(screen.getByRole('article', { name: 'Productos bajo mínimo' })).toHaveTextContent('1')
    expect(screen.getByRole('article', { name: 'Movimientos de hoy' })).toHaveTextContent('7')
  })

  it.each<[number, ColorOcupacion]>([[70, 'amarillo'], [90, 'amarillo'], [90.1, 'rojo']])('tarjeta %s % es %s', async (pct, color) => {
    iniciarSesion(usuario('admin'))
    responder(datos({ ocupacion_general: ocup(pct, color) }))
    renderApp('/')
    expect(await screen.findByRole('article', { name: 'Ocupación general' })).toHaveAttribute('data-color', color)
  })

  it('lista la ocupación por zona con % y kg/m³ y colores', async () => {
    iniciarSesion(usuario('operario'))
    responder(datos())
    renderApp('/')
    const lista = await screen.findByRole('list', { name: 'Detalle por zona' })
    const items = within(lista).getAllByRole('listitem')
    expect(items[0]).toHaveTextContent('Zona A: 70,0 % (700 kg · 70 m³)')
    expect(items[0]).toHaveAttribute('data-color', 'amarillo')
    expect(items[1]).toHaveAttribute('data-color', 'rojo')
    expect(screen.getByRole('img', { name: /ocupación por zona/i })).toBeInTheDocument()
  })

  it('formatea miles y decimales de forma uniforme', async () => {
    iniciarSesion(usuario('consulta'))
    const d = datos()
    d.ocupacion_por_zona[0] = { ...d.ocupacion_por_zona[0], carga_kg: 6723.825, capacidad_kg: 11468.7 }
    d.bajo_minimo[0] = { ...d.bajo_minimo[0], stock_total: 13051, stock_minimo: 8155 }
    responder(d)
    renderApp('/')
    const lista = await screen.findByRole('list', { name: 'Detalle por zona' })
    expect(lista).toHaveTextContent('6.723,83 kg')
    const alertas = screen.getByRole('region', { name: 'Alertas de stock mínimo' })
    expect(within(alertas).getByText('13.051')).toBeInTheDocument()
    expect(within(alertas).getByText('8.155')).toBeInTheDocument()
  })

  it('muestra la tabla de alertas y los últimos movimientos', async () => {
    iniciarSesion(usuario('supervisor'))
    responder(datos())
    renderApp('/')
    const alertas = await screen.findByRole('region', { name: 'Alertas de stock mínimo' })
    for (const t of ['SKU-5', 'Tornillo', '4', '10', '6']) expect(within(alertas).getAllByText(t).length).toBeGreaterThan(0)
    const movs = screen.getByRole('region', { name: 'Últimos movimientos' })
    expect(within(movs).getByText('TRASLADO')).toBeInTheDocument()
    expect(within(movs).getByText('Zona A › Pasillo 1 › Estante 1 › Nivel 1')).toBeInTheDocument()
    expect(within(movs).getByText('Ana Pérez')).toBeInTheDocument()
  })

  it('muestra estados vacíos', async () => {
    iniciarSesion(usuario('consulta'))
    responder(datos({ bajo_minimo: [], movimientos_recientes: [], ocupacion_por_zona: [], movimientos_hoy: 0 }))
    renderApp('/')
    expect(await screen.findByText(/Sin alertas/)).toBeInTheDocument()
    expect(screen.getByText(/Aún no hay movimientos/)).toBeInTheDocument()
    expect(screen.getByText(/No hay zonas registradas/)).toBeInTheDocument()
  })

  it('muestra cargando y luego el error del backend con reintento', async () => {
    iniciarSesion(usuario('consulta'))
    mockFetch(() => Response.json({ detail: 'Error interno' }, { status: 500 }))
    renderApp('/')
    expect(screen.getByRole('status')).toHaveTextContent('Cargando')
    expect(await screen.findByRole('alert')).toHaveTextContent('Error interno')
    expect(screen.getByRole('button', { name: 'Reintentar' })).toBeInTheDocument()
  })
})
