import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { iniciarSesion, mockFetch, renderApp, usuario } from './test/utils'

describe('App', () => {
  afterEach(() => {
    localStorage.clear()
    vi.unstubAllGlobals()
  })

  it('sin sesión redirige a /login', () => {
    mockFetch()
    renderApp('/')
    expect(screen.getByRole('button', { name: /Ingresar|Entrar/i })).toBeInTheDocument()
  })

  it('ruta desconocida muestra "no encontrado" dentro del Layout', async () => {
    iniciarSesion(usuario('operario'))
    mockFetch()
    renderApp('/nada')
    expect(await screen.findByText('La página no existe.')).toBeInTheDocument()
  })
})
