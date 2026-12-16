import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

const ana = usuario('operario', { id: 2, username: 'ana', nombre: 'Ana Pérez' })
const pagina = (items = [usuario('admin'), ana]) => Response.json({ items, total: items.length, pagina: 1, tamano: 10 })

beforeEach(() => iniciarSesion(usuario('admin')))
afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('UsuariosPage', () => {
  it('lista usuarios y aplica filtros por rol', async () => {
    const f = mockFetch((url) => (url.includes('/usuarios') ? pagina() : undefined))
    renderApp('/usuarios')
    expect(await screen.findByText('Ana Pérez')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Rol'), { target: { value: 'operario' } })
    await vi.waitFor(() => expect(f.mock.calls.some((c) => String(c[0]).includes('rol=operario'))).toBe(true))
  })

  it('crea un usuario y refresca la lista', async () => {
    const f = mockFetch((url, init) => {
      if (init?.method === 'POST') return Response.json(ana, { status: 201 })
      return url.includes('/usuarios') ? pagina() : undefined
    })
    renderApp('/usuarios')
    await screen.findByText('Ana Pérez')
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    const form = screen.getByRole('form', { name: 'Formulario de usuario' })
    fireEvent.change(within(form).getByLabelText(/^Usuario \(/), { target: { value: 'ana' } })
    fireEvent.change(within(form).getByLabelText('Nombre'), { target: { value: 'Ana Pérez' } })
    fireEvent.change(within(form).getByLabelText(/Contraseña/), { target: { value: 'clave-larga-1' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    await vi.waitFor(() => expect(screen.queryByRole('form')).not.toBeInTheDocument())
    const post = f.mock.calls.find((c) => c[1]?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ username: 'ana', nombre: 'Ana Pérez', password: 'clave-larga-1', rol: 'operario' })
    expect(f.mock.calls.filter((c) => !c[1]?.method).length).toBeGreaterThan(1)
  })

  it('muestra el 409 del backend al crear', async () => {
    mockFetch((url, init) => {
      if (init?.method === 'POST') return Response.json({ detail: 'El usuario ya existe' }, { status: 409 })
      return url.includes('/usuarios') ? pagina() : undefined
    })
    renderApp('/usuarios')
    await screen.findByText('Ana Pérez')
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    const form = screen.getByRole('form', { name: 'Formulario de usuario' })
    fireEvent.change(within(form).getByLabelText(/^Usuario \(/), { target: { value: 'ana' } })
    fireEvent.change(within(form).getByLabelText('Nombre'), { target: { value: 'Ana' } })
    fireEvent.change(within(form).getByLabelText(/Contraseña/), { target: { value: 'clave-larga-1' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('El usuario ya existe')
  })

  it('mientras guarda no se cierra, y un 409 tardío se ve en el formulario', async () => {
    let responder: (r: Response) => void = () => undefined
    mockFetch((url, init) => {
      if (init?.method === 'POST') return new Promise<Response>((r) => { responder = r })
      return url.includes('/usuarios') ? pagina() : undefined
    })
    renderApp('/usuarios')
    await screen.findByText('Ana Pérez')
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    const form = screen.getByRole('form', { name: 'Formulario de usuario' })
    fireEvent.change(within(form).getByLabelText(/^Usuario \(/), { target: { value: 'ana' } })
    fireEvent.change(within(form).getByLabelText('Nombre'), { target: { value: 'Ana' } })
    fireEvent.change(within(form).getByLabelText(/Contraseña/), { target: { value: 'clave-larga-1' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    await vi.waitFor(() => expect(within(form).getByRole('button', { name: 'Cancelar' })).toBeDisabled())
    fireEvent.keyDown(form, { key: 'Escape' })
    responder(Response.json({ detail: 'El usuario ya existe' }, { status: 409 }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('El usuario ya existe')
  })

  it('desactiva con confirmación y muestra el 409 del último admin', async () => {
    const f = mockFetch((url, init) => {
      if (init?.method === 'PATCH') return Response.json({ detail: 'No puede desactivar ni quitar el rol al último administrador activo' }, { status: 409 })
      return url.includes('/usuarios') ? pagina() : undefined
    })
    renderApp('/usuarios')
    await screen.findByText('Ana Pérez')
    fireEvent.click(screen.getByRole('button', { name: 'Desactivar admin' }))
    expect(f.mock.calls.some((c) => c[1]?.method === 'PATCH')).toBe(false)
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }))
    expect(await screen.findByText(/último administrador activo/)).toBeInTheDocument()
    const patch = f.mock.calls.find((c) => c[1]?.method === 'PATCH')
    expect(String(patch?.[0])).toContain('/usuarios/1')
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ activo: false })
  })

  it('muestra el estado vacío cuando no hay usuarios', async () => {
    mockFetch((url) => (url.includes('/usuarios') ? Response.json({ items: [], total: 0, pagina: 1, tamano: 10 }) : undefined))
    renderApp('/usuarios')
    expect(await screen.findByText('No hay usuarios con esos filtros.')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('el formulario limita username y contraseña', async () => {
    mockFetch((url) => (url.includes('/usuarios') ? pagina() : undefined))
    renderApp('/usuarios')
    await screen.findByText('Ana Pérez')
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    const u = screen.getByLabelText(/^Usuario \(/)
    expect(u).toHaveAttribute('pattern', '[a-z0-9._\\-]+')
    expect(u).toHaveAttribute('minlength', '3')
    expect(u).toHaveAttribute('maxlength', '50')
    expect(screen.getByLabelText(/Contraseña/)).toHaveAttribute('maxlength', '72')
  })

  it('muestra un 422 de Pydantic como mensaje legible', async () => {
    mockFetch((url, init) => {
      if (init?.method === 'POST') return Response.json({ detail: 'Datos inválidos', errores: [{ campo: 'password', mensaje: 'Debe tener al menos 8 caracteres' }] }, { status: 422 })
      return url.includes('/usuarios') ? pagina() : undefined
    })
    renderApp('/usuarios')
    await screen.findByText('Ana Pérez')
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    const form = screen.getByRole('form', { name: 'Formulario de usuario' })
    fireEvent.change(within(form).getByLabelText(/^Usuario \(/), { target: { value: 'ana' } })
    fireEvent.change(within(form).getByLabelText('Nombre'), { target: { value: 'Ana' } })
    fireEvent.change(within(form).getByLabelText(/Contraseña/), { target: { value: 'clave-larga-1' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('Contraseña: Debe tener al menos 8 caracteres')
  })

  it('muestra error de carga', async () => {
    mockFetch((url) => (url.includes('/usuarios') ? Response.json({ detail: 'Falla' }, { status: 500 }) : undefined))
    renderApp('/usuarios')
    expect(await screen.findByRole('alert')).toHaveTextContent('Falla')
  })
})
