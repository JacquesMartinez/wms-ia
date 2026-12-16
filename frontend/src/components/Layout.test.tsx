import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Rol } from '../api/tipos'
import { DASH_VACIO, iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

const BASE = ['Dashboard', 'Disponibilidad', 'Almacén 3D', 'Historial', 'Asistente IA']
const MENU: Record<Rol, string[]> = {
  admin: [...BASE, 'Registrar movimiento', 'Productos', 'Ubicaciones', 'Reportes', 'Revisión del modelo 3D', 'Usuarios'],
  supervisor: [...BASE, 'Registrar movimiento', 'Productos', 'Reportes'],
  operario: [...BASE, 'Registrar movimiento'],
  consulta: [...BASE, 'Reportes'],
}

function abrir(rol: Rol, ruta = '/') {
  iniciarSesion(usuario(rol, { nombre: 'Ana María Pérez' }))
  mockFetch((url) => (url.endsWith('/dashboard') ? Response.json(DASH_VACIO) : undefined))
  return renderApp(ruta)
}

const menu = () => screen.getByRole('navigation', { name: 'Principal' })

describe('Menú lateral', () => {
  beforeEach(() => vi.stubGlobal('innerWidth', 1440))
  afterEach(() => {
    localStorage.clear()
    vi.unstubAllGlobals()
  })

  it.each(Object.keys(MENU) as Rol[])('el rol %s ve solo las pantallas que puede abrir', (rol) => {
    abrir(rol)
    const enlaces = within(menu()).getAllByRole('link').map((a) => a.textContent)
    expect(enlaces.sort()).toEqual([...MENU[rol]].sort())
    // Un grupo sin entradas no deja su título suelto.
    expect(within(menu()).queryByText('Administración') !== null).toBe(rol === 'admin')
  })

  it('marca la pantalla actual y solo esa', () => {
    abrir('admin', '/historial')
    const actuales = within(menu()).getAllByRole('link').filter((a) => a.getAttribute('aria-current') === 'page')
    expect(actuales.map((a) => a.textContent)).toEqual(['Historial'])
  })

  it('contraer el menú se recuerda al volver y los enlaces conservan su nombre', () => {
    const { unmount } = abrir('operario')
    fireEvent.click(screen.getByRole('button', { name: 'Contraer menú' }))
    unmount()
    abrir('operario')
    expect(screen.getByRole('button', { name: 'Expandir menú' })).toBeInTheDocument()
    expect(within(menu()).getByRole('link', { name: 'Disponibilidad' })).toBeInTheDocument()
  })

  it('en pantallas chicas se abre como cajón y se cierra con Escape o al elegir', () => {
    abrir('operario')
    const abrirMenu = screen.getByRole('button', { name: 'Abrir menú' })
    fireEvent.click(abrirMenu)
    expect(abrirMenu).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('button', { name: 'Cerrar menú' })).toHaveFocus()
    expect(abrirMenu.closest('[inert]')).not.toBeNull() // Tab no llega al contenido de atrás
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(abrirMenu).toHaveAttribute('aria-expanded', 'false')
    expect(abrirMenu).toHaveFocus()
    expect(abrirMenu.closest('[inert]')).toBeNull()
    fireEvent.click(abrirMenu)
    fireEvent.click(within(menu()).getByRole('link', { name: 'Historial' }))
    expect(abrirMenu).toHaveAttribute('aria-expanded', 'false')
  })

  it('si la ventana pasa a tamaño de escritorio con el cajón abierto, el contenido no queda bloqueado', () => {
    abrir('operario')
    const abrirMenu = screen.getByRole('button', { name: 'Abrir menú' })
    fireEvent.click(abrirMenu)
    fireEvent(window, new Event('resize')) // innerWidth = 1440
    expect(abrirMenu.closest('[inert]')).toBeNull()
  })
})
