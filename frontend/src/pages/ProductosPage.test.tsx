import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Producto } from '../api/productos'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

const filtro: Producto = {
  id: 7, sku: 'FIL-001', nombre: 'Filtro de aceite', categoria: 'Filtros', unidad_medida: 'unidad', largo_m: 0.2, ancho_m: 0.1, alto_m: 0.1,
  volumen_m3: 0.002, peso_kg: 0.5, stock_minimo: 5, permite_decimales: false, activo: true, stock_total: 0, bajo_minimo: true,
}

type Escritura = (init: RequestInit) => Response
function api(items: Producto[] = [filtro], escribir?: Escritura) {
  return mockFetch((url, init) => {
    if (init?.method && escribir) return escribir(init)
    if (url.endsWith('/productos/categorias')) return Response.json(['Filtros', 'Motor'])
    if (url.includes('/productos?')) return Response.json({ items, total: items.length, pagina: 1, tamano: 15 })
    return undefined
  })
}
const enviado = (f: ReturnType<typeof api>, metodo: string) => {
  const c = f.mock.calls.find((x) => x[1]?.method === metodo)
  return { url: String(c?.[0]), cuerpo: JSON.parse(String(c?.[1]?.body)) as unknown }
}
const escribir = (raiz: HTMLElement, campo: string | RegExp, valor: string) => fireEvent.change(within(raiz).getByLabelText(campo), { target: { value: valor } })

beforeEach(() => iniciarSesion(usuario('supervisor')))
afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('ProductosPage', () => {
  it('AC-07: el supervisor registra un producto y se le ofrece darle stock', async () => {
    const f = api([], () => Response.json(filtro, { status: 201 }))
    renderApp('/productos')
    await screen.findByText(/Aún no hay productos/)
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo producto' }))
    const form = screen.getByRole('form', { name: 'Formulario de producto' })
    escribir(form, 'SKU', 'FIL-001')
    escribir(form, 'Nombre', ' Filtro de aceite ')
    escribir(form, 'Categoría', 'Filtros')
    escribir(form, 'Largo (m)', '0.2')
    escribir(form, 'Ancho (m)', '0.1')
    escribir(form, 'Alto (m)', '0.1')
    escribir(form, 'Peso (kg)', '0.5')
    escribir(form, /Stock mínimo/, '5')
    expect(within(form).getByText(/Ocupa 2 litros/)).toBeInTheDocument()
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText(/FIL-001 · Filtro de aceite registrado/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Registrar entrada' })).toHaveAttribute('href', '/movimientos/nuevo')
    expect(screen.queryByRole('form')).not.toBeInTheDocument()
    expect(enviado(f, 'POST').cuerpo).toEqual({
      sku: 'FIL-001', nombre: 'Filtro de aceite', categoria: 'Filtros', unidad_medida: 'unidad', largo_m: 0.2, ancho_m: 0.1, alto_m: 0.1,
      peso_kg: 0.5, stock_minimo: 5, permite_decimales: false,
    })
  })

  it('AC-08: el SKU duplicado se explica sin cerrar ni vaciar el formulario', async () => {
    api([filtro], () => Response.json({ detail: 'Ya existe un producto con el SKU FIL-001' }, { status: 409 }))
    renderApp('/productos')
    fireEvent.click(screen.getByRole('button', { name: 'Nuevo producto' }))
    const form = screen.getByRole('form')
    for (const [campo, valor] of [['SKU', 'FIL-001'], ['Nombre', 'Otro'], ['Categoría', 'Motor'], ['Largo (m)', '1'], ['Ancho (m)', '1'], ['Alto (m)', '1'], ['Peso (kg)', '1']]) escribir(form, campo, valor)
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('Ya existe un producto con el SKU FIL-001')
    expect(within(form).getByLabelText('Nombre')).toHaveValue('Otro')
  })

  it('AC-11: editar el stock mínimo envía solo ese cambio y no ofrece cambiar el SKU', async () => {
    const f = api([filtro], () => Response.json({ ...filtro, stock_minimo: 12 }))
    renderApp('/productos')
    fireEvent.click(await screen.findByRole('button', { name: 'Editar FIL-001' }))
    const form = screen.getByRole('form')
    expect(within(form).queryByLabelText('SKU')).not.toBeInTheDocument()
    escribir(form, /Stock mínimo/, '12')
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    await vi.waitFor(() => expect(screen.queryByRole('form')).not.toBeInTheDocument())
    expect(enviado(f, 'PATCH')).toEqual({ url: expect.stringMatching(/\/productos\/7$/), cuerpo: { stock_minimo: 12 } })
  })

  it('AC-60: si el nuevo peso no cabe en un nivel, muestra cuál', async () => {
    api([filtro], () => Response.json({ detail: 'El cambio dejaría por encima de su capacidad: Zona A › Nivel 1', niveles_excedidos: [1] }, { status: 409 }))
    renderApp('/productos')
    fireEvent.click(await screen.findByRole('button', { name: 'Editar FIL-001' }))
    const form = screen.getByRole('form')
    escribir(form, 'Peso (kg)', '900')
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('Zona A › Nivel 1')
  })

  it('desactiva con confirmación', async () => {
    const f = api([filtro], () => Response.json({ ...filtro, activo: false }))
    renderApp('/productos')
    fireEvent.click(await screen.findByRole('button', { name: 'Desactivar FIL-001' }))
    expect(f.mock.calls.some((c) => c[1]?.method)).toBe(false)
    fireEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Desactivar' }))
    await vi.waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument())
    expect(enviado(f, 'PATCH').cuerpo).toEqual({ activo: false })
  })

  it('con stock explica por qué no se puede desactivar, sin llamar a la API', async () => {
    const f = api([{ ...filtro, stock_total: 8, bajo_minimo: false }])
    renderApp('/productos')
    fireEvent.click(await screen.findByRole('button', { name: 'Desactivar FIL-001' }))
    const d = screen.getByRole('alertdialog')
    expect(d).toHaveTextContent('aún hay 8 en stock')
    expect(within(d).queryByRole('button', { name: 'Desactivar' })).not.toBeInTheDocument()
    expect(f.mock.calls.some((c) => c[1]?.method)).toBe(false)
  })

  it('muestra el peso con los 3 decimales que admite', async () => {
    api([{ ...filtro, peso_kg: 0.004 }])
    renderApp('/productos')
    expect(await screen.findByText('0,004 kg')).toBeInTheDocument()
  })

  it('filtra por texto, categoría y estado', async () => {
    const f = api()
    renderApp('/productos')
    await screen.findByRole('option', { name: 'Motor' })
    expect(f.mock.calls.some((c) => String(c[0]).includes('activo=true'))).toBe(true)
    fireEvent.change(screen.getByLabelText('Buscar por SKU o nombre'), { target: { value: 'filtro' } })
    fireEvent.change(screen.getByLabelText('Categoría'), { target: { value: 'Motor' } })
    fireEvent.change(screen.getByLabelText('Estado'), { target: { value: '' } })
    await vi.waitFor(() => {
      const ultima = String(f.mock.calls.at(-1)?.[0])
      expect(ultima).toContain('q=filtro')
      expect(ultima).toContain('categoria=Motor')
      expect(ultima).not.toContain('activo=')
    })
  })

  it('al desactivar el único producto de la última página vuelve a la anterior', async () => {
    const primera = Array.from({ length: 15 }, (_, i) => ({ ...filtro, id: 100 + i, sku: `P-${i}` }))
    let quedan = [...primera, filtro]
    mockFetch((url, init) => {
      if (init?.method === 'PATCH') {
        quedan = primera
        return Response.json({ ...filtro, activo: false })
      }
      if (url.endsWith('/productos/categorias')) return Response.json(['Filtros'])
      const pagina = Number(/[?&]pagina=(\d+)/.exec(url)?.[1])
      return url.includes('/productos?') ? Response.json({ items: quedan.slice((pagina - 1) * 15, pagina * 15), total: quedan.length, pagina, tamano: 15 }) : undefined
    })
    renderApp('/productos')
    fireEvent.click(await screen.findByRole('button', { name: 'Siguiente' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Desactivar FIL-001' }))
    fireEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Desactivar' }))
    expect(await screen.findByText('Página 1 de 1 (15 productos)')).toBeInTheDocument()
    expect(await screen.findByText('P-0')).toBeInTheDocument()
  })

  it('filtrar desde otra página vuelve a la primera', async () => {
    const f = mockFetch((url) => {
      if (url.endsWith('/productos/categorias')) return Response.json(['Filtros'])
      const pagina = Number(/[?&]pagina=(\d+)/.exec(url)?.[1])
      return url.includes('/productos?') ? Response.json({ items: [filtro], total: 16, pagina, tamano: 15 }) : undefined
    })
    renderApp('/productos')
    fireEvent.click(await screen.findByRole('button', { name: 'Siguiente' }))
    await screen.findByText(/Página 2 de 2/)
    fireEvent.change(screen.getByLabelText('Estado'), { target: { value: 'false' } })
    await vi.waitFor(() => expect(String(f.mock.calls.at(-1)?.[0])).toContain('activo=false'))
    expect(String(f.mock.calls.at(-1)?.[0])).toContain('pagina=1&')
  })

  it('si la categoría filtrada deja de existir, el filtro vuelve a Todas', async () => {
    let p = { ...filtro, categoria: 'Motro' }
    mockFetch((url, init) => {
      if (init?.method === 'PATCH') {
        p = { ...p, categoria: 'Motor' }
        return Response.json(p)
      }
      if (url.endsWith('/productos/categorias')) return Response.json([p.categoria])
      if (!url.includes('/productos?')) return undefined
      const c = /categoria=(\w+)/.exec(url)?.[1]
      const items = !c || c === p.categoria ? [p] : []
      return Response.json({ items, total: items.length, pagina: 1, tamano: 15 })
    })
    renderApp('/productos')
    await screen.findByRole('option', { name: 'Motro' })
    fireEvent.change(screen.getByLabelText('Categoría'), { target: { value: 'Motro' } })
    fireEvent.click(await screen.findByRole('button', { name: 'Editar FIL-001' }))
    const form = screen.getByRole('form')
    escribir(form, 'Categoría', 'Motor')
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByRole('cell', { name: 'Motor' })).toBeInTheDocument()
    expect(screen.getByLabelText('Categoría')).toHaveValue('')
  })

  it.each([['crear', 'POST'], ['editar', 'PATCH']])('al %s vuelve a pedir la lista', async (accion, metodo) => {
    const f = api([filtro], () => Response.json(filtro))
    renderApp('/productos')
    await screen.findByText('FIL-001')
    fireEvent.click(screen.getByRole('button', { name: accion === 'crear' ? 'Nuevo producto' : 'Editar FIL-001' }))
    const form = screen.getByRole('form')
    if (accion === 'crear') for (const [campo, valor] of [['SKU', 'X'], ['Nombre', 'X'], ['Categoría', 'X'], ['Largo (m)', '1'], ['Ancho (m)', '1'], ['Alto (m)', '1'], ['Peso (kg)', '1']]) escribir(form, campo, valor)
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    await vi.waitFor(() => expect(screen.queryByRole('form')).not.toBeInTheDocument())
    const i = f.mock.calls.findIndex((c) => c[1]?.method === metodo)
    expect(f.mock.calls.slice(i + 1).some((c) => String(c[0]).includes('/productos?'))).toBe(true)
  })

  it('AC-08: no envía peso o medidas en cero ni stock mínimo negativo', async () => {
    const f = api([filtro], () => Response.json(filtro))
    renderApp('/productos')
    fireEvent.click(await screen.findByRole('button', { name: 'Editar FIL-001' }))
    const form = screen.getByRole('form')
    for (const [campo, malo, bueno] of [['Peso (kg)', '0', '1'], ['Largo (m)', '0', '1'], [/Stock mínimo/, '-1', '0']] as const) {
      escribir(form, campo, malo)
      expect(within(form).getByLabelText(campo)).toBeInvalid()
      fireEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
      escribir(form, campo, bueno)
      expect(within(form).getByLabelText(campo)).toBeValid()
    }
    expect(f.mock.calls.some((c) => c[1]?.method)).toBe(false)
  })

  it.each(['operario', 'consulta'] as const)('AC-11: el rol %s no entra', (rol) => {
    iniciarSesion(usuario(rol))
    const f = api()
    renderApp('/productos')
    expect(screen.getByText(/Acceso denegado/)).toBeInTheDocument()
    expect(f.mock.calls.some((c) => String(c[0]).includes('/productos'))).toBe(false)
  })
})
