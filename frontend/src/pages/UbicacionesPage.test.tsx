import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Nivel, Zona } from '../api/ubicaciones'
import { siguienteCodigo } from '../components/ubicaciones/utils'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

const nivel = (numero: number): Nivel => ({
  id: 100 + numero, estante_id: 30, numero, alto_m: 1, capacidad_kg: 1200, capacidad_m3: 3, activo: true, ruta: `Zona A › Pasillo P1 › Estante E1 › Nivel ${numero}`,
  carga_kg: 600, carga_m3: 1, ocupacion_pct: 50, color: 'verde',
})
const ARBOL: Zona[] = [
  {
    id: 1, codigo: 'A', nombre: 'Repuestos', descripcion: null,
    pasillos: [
      { id: 10, zona_id: 1, codigo: 'P1', ancho_m: 3, estantes: [{ id: 30, pasillo_id: 10, codigo: 'E1', largo_m: 3.5, fondo_m: 1, alto_m: 3, niveles: [nivel(1), nivel(2)] }] },
      { id: 11, zona_id: 1, codigo: 'P2', ancho_m: 2.5, estantes: [] },
    ],
  },
]
const ALMACEN = { nombre: 'Almacén principal', largo_m: 40, ancho_m: 25, alto_m: 8, entrada: { x: 0, z: 12 } }
const AL_DIA = { publicado: true, desactualizado: false, niveles_faltantes: [], niveles_sobrantes: [], estructura_cambiada: false, mensaje: null }

function api({ arbol = ARBOL, sync = AL_DIA as object, escribir }: { arbol?: Zona[]; sync?: object; escribir?: () => Response } = {}) {
  return mockFetch((url, init) => {
    if (init?.method && escribir) return escribir()
    if (url.endsWith('/ubicaciones/arbol')) return Response.json(arbol)
    if (url.endsWith('/almacen')) return Response.json(ALMACEN)
    if (url.endsWith('/sincronizacion')) return Response.json(sync)
    return undefined
  })
}
const enviados = (f: ReturnType<typeof api>) =>
  f.mock.calls.filter((c) => c[1]?.method).map((c) => ({ metodo: c[1]?.method, ruta: String(c[0]).replace(/^.*\/api\/v1/, ''), cuerpo: c[1]?.body ? (JSON.parse(String(c[1].body)) as unknown) : null }))
/** Tras la escritura se volvió a pedir el árbol. */
const recargas = (f: ReturnType<typeof api>) => f.mock.calls.slice(f.mock.calls.findIndex((c) => c[1]?.method) + 1).some((c) => String(c[0]).endsWith('/ubicaciones/arbol'))
const escribir = (campo: string | RegExp, valor: string) => fireEvent.change(within(screen.getByRole('form')).getByLabelText(campo), { target: { value: valor } })
const pulsar = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
const cerrado = () => vi.waitFor(() => expect(screen.queryByRole('form')).not.toBeInTheDocument())

beforeEach(() => {
  vi.stubGlobal('innerWidth', 1440)
  iniciarSesion(usuario('admin'))
})
afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('UbicacionesPage', () => {
  it('muestra el primer pasillo con sus niveles, el 1 abajo como en el estante', async () => {
    api()
    renderApp('/ubicaciones')
    const tabla = await screen.findByRole('table', { name: /Niveles del estante E1/ })
    expect(within(tabla).getAllByRole('rowheader').map((h) => h.textContent)).toEqual(['Nivel 2', 'Nivel 1'])
    expect(await screen.findByText(/40 m de largo, 25 m de ancho/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /^Pasillo P2/ }))
    expect(screen.getByText(/Este pasillo no tiene estantes/)).toBeInTheDocument()
  })

  it('AC-09: crea zona, pasillo, estante y nivel, cada uno ligado a su padre', async () => {
    const f = api({ escribir: () => Response.json({ id: 11 }, { status: 201 }) })
    renderApp('/ubicaciones')
    await screen.findByRole('table')

    pulsar('Nueva zona')
    escribir('Código', 'B')
    escribir('Nombre', 'Retail')
    pulsar('Guardar')
    await cerrado()

    pulsar('Agregar pasillo a la zona A') // propone el código que sigue
    pulsar('Guardar')
    await cerrado()
    // El pasillo recién creado (id 11) queda elegido: lo siguiente es ponerle estantes.
    expect(screen.getByRole('region', { name: 'Pasillo P2 de la zona A' })).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /^Pasillo P1/ }))
    pulsar('Agregar estante') // parte de las medidas del último
    pulsar('Guardar')
    await cerrado()

    pulsar('Agregar nivel al estante E1')
    escribir('Peso máximo (kg)', '800')
    pulsar('Guardar')
    await cerrado()

    expect(enviados(f)).toEqual([
      { metodo: 'POST', ruta: '/ubicaciones/zonas', cuerpo: { codigo: 'B', nombre: 'Retail', descripcion: null } },
      { metodo: 'POST', ruta: '/ubicaciones/pasillos', cuerpo: { zona_id: 1, codigo: 'P3', ancho_m: 3 } },
      { metodo: 'POST', ruta: '/ubicaciones/estantes', cuerpo: { pasillo_id: 10, codigo: 'E2', largo_m: 3.5, fondo_m: 1, alto_m: 3 } },
      { metodo: 'POST', ruta: '/ubicaciones/niveles', cuerpo: { estante_id: 30, numero: 3, alto_m: 1, capacidad_kg: 800, capacidad_m3: 3 } },
    ])
  })

  it('"Guardar y agregar otro" sigue con el número siguiente sin cerrar', async () => {
    const f = api({ escribir: () => Response.json({ id: 1 }, { status: 201 }) })
    renderApp('/ubicaciones')
    await screen.findByRole('table')
    pulsar('Agregar nivel al estante E1')
    // Enter usa el primer submit del formulario: debe ser "Guardar".
    expect(screen.getByRole('form').querySelector('[type=submit]')).toHaveTextContent(/^Guardar$/)
    escribir('Peso máximo (kg)', '0')
    pulsar('Guardar y agregar otro')
    expect(enviados(f)).toEqual([]) // también valida
    escribir('Peso máximo (kg)', '800')
    pulsar('Guardar y agregar otro')
    expect(await screen.findByText('Nivel 3 agregado.')).toBeInTheDocument()
    expect(screen.getByLabelText(/^Número/)).toHaveValue(4)
    expect(screen.getByRole('button', { name: 'Cerrar' })).toBeInTheDocument()
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Guardar' })).toBeEnabled())
    pulsar('Guardar')
    await cerrado()
    expect(enviados(f).map((e) => (e.cuerpo as { numero: number }).numero)).toEqual([3, 4])
  })

  it('AC-59: si la capacidad nueva no alcanza para la carga, lo dice en el formulario', async () => {
    const f = api({ escribir: () => Response.json({ detail: 'El cambio dejaría el nivel por encima de su capacidad: 600 kg de 100 kg' }, { status: 409 }) })
    renderApp('/ubicaciones')
    await screen.findByRole('table')
    pulsar('Editar nivel 1 del estante E1')
    escribir('Peso máximo (kg)', '100')
    pulsar('Guardar')
    expect(await within(screen.getByRole('form')).findByRole('alert')).toHaveTextContent('600 kg de 100 kg')
    expect(enviados(f)).toEqual([{ metodo: 'PATCH', ruta: '/ubicaciones/niveles/101', cuerpo: { capacidad_kg: 100 } }])
  })

  it.each([
    ['zona A', 'Nombre', 'Partes', '/ubicaciones/zonas/1', { nombre: 'Partes' }],
    ['pasillo P1', 'Ancho para circular (m)', '4', '/ubicaciones/pasillos/10', { ancho_m: 4 }],
    ['estante E1', 'Alto (m)', '3.5', '/ubicaciones/estantes/30', { alto_m: 3.5 }],
    ['nivel 2 del estante E1', 'Alto (m)', '1.5', '/ubicaciones/niveles/102', { alto_m: 1.5 }],
  ])('editar %s envía solo lo que cambió y recarga la estructura', async (que, campo, valor, ruta, cuerpo) => {
    const f = api({ escribir: () => Response.json({ id: 1 }) })
    renderApp('/ubicaciones')
    await screen.findByRole('table')
    pulsar(`Editar ${que}`)
    escribir(campo, valor)
    pulsar('Guardar')
    await cerrado()
    expect(enviados(f)).toEqual([{ metodo: 'PATCH', ruta, cuerpo }])
    expect(recargas(f)).toBe(true)
  })

  it('no ofrece eliminar lo que tiene contenido y elimina lo vacío', async () => {
    const f = api({ escribir: () => new Response(null, { status: 204 }) })
    renderApp('/ubicaciones')
    await screen.findByRole('table')
    pulsar('Eliminar zona A')
    expect(screen.getByRole('alertdialog')).toHaveTextContent('contiene 2 pasillos')
    expect(within(screen.getByRole('alertdialog')).queryByRole('button', { name: 'Eliminar' })).not.toBeInTheDocument()
    pulsar('Cerrar')
    fireEvent.click(screen.getByRole('button', { name: /^Pasillo P2/ }))
    pulsar('Eliminar pasillo P2')
    pulsar('Eliminar')
    await vi.waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument())
    expect(enviados(f)).toEqual([{ metodo: 'DELETE', ruta: '/ubicaciones/pasillos/11', cuerpo: null }])
    expect(recargas(f)).toBe(true)
  })

  it('un nivel con movimientos no se elimina: muestra qué hacer', async () => {
    api({ escribir: () => Response.json({ detail: 'El nivel tiene movimientos; desactívelo en su lugar' }, { status: 409 }) })
    renderApp('/ubicaciones')
    await screen.findByRole('table')
    pulsar('Eliminar nivel 1 del estante E1')
    pulsar('Eliminar')
    expect(await within(screen.getByRole('alertdialog')).findByRole('alert')).toHaveTextContent('desactívelo en su lugar')
  })

  it('edita las medidas y la entrada del almacén', async () => {
    const f = api({ escribir: () => Response.json(ALMACEN) })
    renderApp('/ubicaciones')
    await screen.findByText('Almacén principal')
    pulsar('Editar datos')
    escribir('Largo (m)', '50')
    pulsar('Guardar')
    await cerrado()
    expect(enviados(f)).toEqual([{ metodo: 'PUT', ruta: '/almacen', cuerpo: { ...ALMACEN, largo_m: 50 } }])
    expect(f.mock.calls.filter((c) => String(c[0]).endsWith('/almacen') && !c[1]?.method).length).toBeGreaterThan(1)
  })

  it.each([['con niveles', ARBOL], ['sin ninguna ubicación', []]])('AC-55: %s, avisa con el texto exacto si el modelo 3D publicado quedó desactualizado', async (_, arbol) => {
    api({ arbol, sync: { ...AL_DIA, desactualizado: true, mensaje: 'Layout desactualizado: genera uno nuevo' } })
    renderApp('/ubicaciones')
    expect(await screen.findByText('Layout desactualizado: genera uno nuevo')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Revisar modelo 3D' })).toHaveAttribute('href', '/almacen/revision')
  })

  it('sin zonas explica cómo empezar', async () => {
    api({ arbol: [] })
    renderApp('/ubicaciones')
    expect(await screen.findByText(/Aún no hay ubicaciones/)).toBeInTheDocument()
  })

  it.each(['supervisor', 'operario', 'consulta'] as const)('AC-09: el rol %s no entra', (rol) => {
    iniciarSesion(usuario(rol))
    const f = api()
    renderApp('/ubicaciones')
    expect(screen.getByText(/Acceso denegado/)).toBeInTheDocument()
    expect(f.mock.calls.some((c) => String(c[0]).includes('/ubicaciones'))).toBe(false)
  })
})

describe('siguienteCodigo', () => {
  it.each([
    [['P1', 'P2'], 'P3'],
    [['E08', 'E09'], 'E10'],
    [['P10', 'P9'], 'P11'],
    [['FRIO'], 'P1'],
    [[], 'P1'],
  ])('%j -> %s', (codigos, esperado) => {
    expect(siguienteCodigo(codigos, 'P1')).toBe(esperado)
  })
})
