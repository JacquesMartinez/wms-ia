import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DASH_VACIO, iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

function llenarLogin() {
  fireEvent.change(screen.getByLabelText('Usuario'), { target: { value: 'Admin' } })
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'secreta123' } })
  fireEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
}

describe('Login y rutas protegidas', () => {
  it('login correcto guarda la sesión y redirige al inicio', async () => {
    const fetchMock = mockFetch(
      (url) => (url.endsWith('/auth/login') ? Response.json({ access_token: 'abc', token_type: 'bearer', expira_en: 3600, usuario: usuario('admin') }) : undefined),
      (url) => (url.endsWith('/dashboard') ? Response.json(DASH_VACIO) : undefined),
    )
    renderApp('/login')
    llenarLogin()
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
    expect(localStorage.getItem('wms_token')).toBe('abc')
    // Nombre y rol, cada uno en su línea.
    expect(within(screen.getByRole('group', { name: 'Sesión' })).getAllByText('Administrador')).toHaveLength(2)
    const llamada = fetchMock.mock.calls[0]
    expect(JSON.parse(String(llamada[1]?.body))).toEqual({ username: 'admin', password: 'secreta123' })
  })

  it('login con 401 muestra el mensaje del backend', async () => {
    mockFetch(() => Response.json({ detail: 'Credenciales inválidas' }, { status: 401 }))
    renderApp('/login')
    llenarLogin()
    expect(await screen.findByRole('alert')).toHaveTextContent('Credenciales inválidas')
    expect(localStorage.getItem('wms_token')).toBeNull()
  })

  it('sin sesión, una ruta protegida redirige a /login', () => {
    mockFetch()
    renderApp('/')
    expect(screen.getByRole('button', { name: 'Ingresar' })).toBeInTheDocument()
  })

  it('un 401 con sesión activa cierra la sesión y vuelve a /login', async () => {
    iniciarSesion(usuario('operario'))
    mockFetch(() => Response.json({ detail: 'Token inválido' }, { status: 401 }))
    renderApp('/')
    expect(await screen.findByRole('button', { name: 'Ingresar' })).toBeInTheDocument()
    expect(localStorage.getItem('wms_token')).toBeNull()
  })

  it('cerrar sesión limpia el estado', async () => {
    iniciarSesion(usuario('operario'))
    mockFetch(() => Response.json(DASH_VACIO))
    renderApp('/')
    fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Ingresar' })).toBeInTheDocument())
  })

  it('un no-admin no ve el enlace a Usuarios y recibe acceso denegado', () => {
    iniciarSesion(usuario('supervisor'))
    mockFetch()
    renderApp('/usuarios')
    expect(screen.queryByRole('link', { name: 'Usuarios' })).not.toBeInTheDocument()
    expect(screen.getByText('Acceso denegado')).toBeInTheDocument()
  })

  it('el admin ve el enlace a Usuarios', () => {
    iniciarSesion(usuario('admin'))
    mockFetch(() => Response.json(DASH_VACIO))
    renderApp('/')
    expect(screen.getByRole('link', { name: 'Usuarios' })).toBeInTheDocument()
  })

  it('al montar revalida con /auth/me: un rol degradado deja de ver Usuarios', async () => {
    iniciarSesion(usuario('admin'))
    mockFetch(
      (url) => (url.endsWith('/auth/me') ? Response.json(usuario('operario', { nombre: 'Nuevo Nombre' })) : undefined),
      () => Response.json(DASH_VACIO),
    )
    renderApp('/')
    expect(await screen.findByText('Nuevo Nombre')).toBeInTheDocument()
    expect(within(screen.getByRole('group', { name: 'Sesión' })).getByText('Operario')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Usuarios' })).not.toBeInTheDocument()
    expect(JSON.parse(localStorage.getItem('wms_usuario') ?? '{}').rol).toBe('operario')
  })

  it('si /auth/me responde 401 cierra la sesión', async () => {
    iniciarSesion(usuario('admin'))
    mockFetch(() => Response.json({ detail: 'Token inválido' }, { status: 401 }))
    renderApp('/')
    expect(await screen.findByRole('button', { name: 'Ingresar' })).toBeInTheDocument()
  })
})
