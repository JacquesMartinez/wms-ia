import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LAYOUT_PRUEBA } from '../almacen3d/fixtures'
import type { Visor3DProps } from '../almacen3d/Visor3D'
import type { NivelDetalle } from '../api/almacen'
import type { LayoutOut, Sincronizacion } from '../api/layout'
import type { Rol } from '../api/tipos'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

// jsdom no tiene WebGL: el visor se simula con un marcador que expone lo que recibe.
vi.mock('../almacen3d/Visor3D', () => ({
  default: (p: Visor3DProps) => (
    <div
      data-testid="visor"
      data-resaltados={(p.resaltados ?? []).join(',')}
      data-colores={p.estado?.niveles.map((n) => `${n.nivel_id}:${n.color}`).join(',') ?? ''}
      data-niveles={p.layout.estantes.reduce((s, e) => s + e.niveles.length, 0)}
      data-ruta={p.ruta ? JSON.stringify(p.ruta) : ''}
    >
      <button type="button" onClick={() => p.onSeleccionar?.(6)}>Elegir nivel 6</button>
    </div>
  ),
}))

const LAYOUT: LayoutOut = {
  id: 4, version: 3, estado: 'publicado', layout: LAYOUT_PRUEBA, valido: true, errores: [], advertencias: [], origen: 'determinista',
  creado_en: '2026-12-16T10:00:00Z', publicado_en: '2026-12-16T10:00:00Z',
}

const ESTADO = {
  generado_en: '2026-12-16T10:00:00Z',
  layout_version: 3,
  niveles: [
    { nivel_id: 6, carga_kg: 100, carga_m3: 1, ocupacion_pct: 50, color: 'verde' },
    { nivel_id: 7, carga_kg: 950, carga_m3: 1, ocupacion_pct: 95, color: 'rojo' },
  ],
}

function mov(id: number) {
  return {
    id, tipo: 'ENTRADA', producto: { id: 1, sku: 'FIL-001', nombre: 'Filtro de aceite' }, cantidad: id, origen: null,
    destino: { id: 6, ruta: 'x' }, usuario: { id: 1, username: 'op', nombre: 'Operario Demo' }, fecha: '2026-12-15T10:00:00Z',
  }
}

const DETALLE: NivelDetalle = {
  nivel: { id: 6, estante_id: 1, numero: 1, alto_m: 1, capacidad_kg: 1200, capacidad_m3: 3, activo: true, ruta: 'Zona A › Pasillo P1 › Estante E1 › Nivel 1' },
  contenido: [{ producto: { id: 1, sku: 'FIL-001', nombre: 'Filtro de aceite' }, cantidad: 40 }],
  carga_kg: 600, carga_m3: 1.5, ocupacion_pct: 50, color: 'verde',
  ultimos_movimientos: [1, 2, 3, 4, 5, 6, 7].map(mov) as unknown as NivelDetalle['ultimos_movimientos'],
}

const SYNC: Sincronizacion = { publicado: true, desactualizado: true, niveles_faltantes: [9], niveles_sobrantes: [], estructura_cambiada: true, mensaje: 'Layout desactualizado: genera uno nuevo' }
const AVISO = 'Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta.'

interface Escenario {
  layout?: unknown
  detalle?: () => Response | Promise<Response>
  eventos?: () => Response
  buscar?: (q: string) => Response | Promise<Response>
  ruta?: (p: URLSearchParams) => Response | Promise<Response>
}

const NIVEL_6 = { nivel_id: 6, estante_id: 1, ruta: 'Zona A › Pasillo P1 › Estante E1 › Nivel 1', cantidad: 40 }
const NIVEL_20 = { nivel_id: 20, estante_id: 2, ruta: 'Zona B › Pasillo P2 › Estante E2 › Nivel 1', cantidad: 15 }
const FILTRO = { producto: { id: 1, sku: 'FIL-001', nombre: 'Filtro de aceite' }, niveles: [NIVEL_6, NIVEL_20] }
const BUJIA = { producto: { id: 2, sku: 'BUJ-010', nombre: 'Bujía iridio' }, niveles: [{ ...NIVEL_20, cantidad: 8 }] }

const rutaOk = (puntos: [number, number][] = [[0, 12], [5, 12], [5, 10]], longitud_m = 42.5): Response =>
  Response.json({ encontrada: true, motivo: 'ok', puntos, longitud_m, mensaje: null })

function api(e: Escenario = {}) {
  return mockFetch((url) => {
    if (url.endsWith('/almacen/eventos')) return e.eventos ? e.eventos() : new Response(new ReadableStream<Uint8Array>({ start() {} }), { status: 200 })
    if (url.endsWith('/almacen/layout')) return Response.json(e.layout ?? { publicado: true, layout: LAYOUT, mensaje: null })
    if (url.endsWith('/almacen/estado')) return Response.json(ESTADO)
    if (url.endsWith('/almacen/layout/sincronizacion')) return Response.json(SYNC)
    if (url.endsWith('/ubicaciones/arbol')) return Response.json([])
    if (url.endsWith('/ubicaciones/niveles/6')) return e.detalle ? e.detalle() : Response.json(DETALLE)
    if (url.includes('/almacen/buscar')) {
      const q = new URL(url, 'http://x').searchParams.get('q') ?? ''
      return e.buscar ? e.buscar(q) : Response.json(q.toLowerCase().includes('filtro') ? [FILTRO] : q.toLowerCase().includes('buj') ? [BUJIA] : [])
    }
    if (url.includes('/almacen/ruta')) {
      const p = new URL(url, 'http://x').searchParams
      return e.ruta ? e.ruta(p) : rutaOk()
    }
    return undefined
  })
}

const pidio = (fn: ReturnType<typeof mockFetch>, parte: string) => fn.mock.calls.some((c) => c[0].includes(parte))
const pedidas = (fn: ReturnType<typeof mockFetch>, parte: string) => fn.mock.calls.map((c) => c[0]).filter((u) => u.includes(parte))
const escribir = (texto: string) => fireEvent.change(screen.getByRole('searchbox', { name: /Buscar producto/ }), { target: { value: texto } })

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('Almacén 3D', () => {
  it.each<Rol>(['admin', 'supervisor', 'operario', 'consulta'])('el rol %s ve el enlace "Almacén 3D" y la página', async (rol) => {
    iniciarSesion(usuario(rol))
    api()
    renderApp('/almacen/3d')
    expect(await screen.findByRole('link', { name: 'Almacén 3D' })).toHaveAttribute('href', '/almacen/3d')
    expect(await screen.findByTestId('visor')).toBeInTheDocument()
  })

  it('sin layout publicado muestra el aviso del backend y no monta el visor ni pide el estado', async () => {
    iniciarSesion(usuario('operario'))
    const fn = api({ layout: { publicado: false, layout: null, mensaje: AVISO } })
    renderApp('/almacen/3d')
    expect(await screen.findByText(AVISO)).toBeInTheDocument()
    expect(screen.queryByTestId('visor')).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(pidio(fn, '/almacen/estado')).toBe(false)
    // AC-74: sin modelo publicado no hay buscador 3D ni se pide ninguna ruta.
    expect(screen.queryByRole('search')).not.toBeInTheDocument()
    expect(pidio(fn, '/almacen/ruta')).toBe(false)
    expect(pidio(fn, '/almacen/buscar')).toBe(false)
  })

  it('con layout publicado dibuja todos los niveles, pinta el estado y muestra la leyenda y el indicador En vivo', async () => {
    iniciarSesion(usuario('operario'))
    api()
    renderApp('/almacen/3d')
    const visor = await screen.findByTestId('visor')
    expect(visor).toHaveAttribute('data-niveles', '5')
    await waitFor(() => expect(visor).toHaveAttribute('data-colores', '6:verde,7:rojo'))
    expect(screen.getByRole('list', { name: 'Leyenda de ocupación' })).toHaveTextContent('Más de 90 %')
    expect(await screen.findByText('En vivo')).toBeInTheDocument()
  })

  it('un error al cargar el layout se muestra con Reintentar', async () => {
    iniciarSesion(usuario('operario'))
    mockFetch((url) => (url.endsWith('/almacen/eventos') ? new Response(new ReadableStream<Uint8Array>({ start() {} })) : Response.json({ detail: 'Error interno' }, { status: 500 })))
    renderApp('/almacen/3d')
    expect(await screen.findByRole('alert')).toHaveTextContent('Error interno')
    expect(screen.getByRole('button', { name: 'Reintentar' })).toBeInTheDocument()
  })

  it('?niveles=6,20 resalta esos niveles y avisa; los ids que no existen se descartan', async () => {
    iniciarSesion(usuario('operario'))
    api()
    renderApp('/almacen/3d?niveles=6,20,999')
    const visor = await screen.findByTestId('visor')
    expect(visor).toHaveAttribute('data-resaltados', '6,20')
    expect(screen.getByText('Resaltando 2 niveles en el almacén.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Quitar resaltado' }))
    await waitFor(() => expect(screen.getByTestId('visor')).toHaveAttribute('data-resaltados', ''))
  })

  it('si ningún nivel del parámetro está en el modelo lo dice', async () => {
    iniciarSesion(usuario('operario'))
    api()
    renderApp('/almacen/3d?niveles=998,999')
    expect(await screen.findByText('Ninguno de los niveles pedidos aparece en el modelo 3D publicado.')).toBeInTheDocument()
  })

  describe('panel de detalle', () => {
    it('al seleccionar un nivel muestra ubicación, contenido, capacidad, % y solo los últimos 5 movimientos', async () => {
      iniciarSesion(usuario('supervisor'))
      api()
      renderApp('/almacen/3d')
      fireEvent.click(await screen.findByRole('button', { name: 'Elegir nivel 6' }))
      const panel = await screen.findByRole('complementary', { name: 'Detalle del nivel' })
      expect(await within(panel).findByText('Zona A › Pasillo P1 › Estante E1 › Nivel 1')).toBeInTheDocument()
      expect(within(panel).getByText('50,0 %')).toBeInTheDocument()
      expect(within(panel).getByText('600 kg de 1.200 kg')).toBeInTheDocument()
      expect(within(panel).getByText('1,5 m³ de 3 m³')).toBeInTheDocument()
      expect(within(within(panel).getByRole('region', { name: 'Contenido' })).getByText('Filtro de aceite')).toBeInTheDocument()
      expect(within(within(panel).getByRole('region', { name: 'Últimos movimientos' })).getAllByRole('listitem')).toHaveLength(5)
      fireEvent.click(within(panel).getByRole('button', { name: 'Cerrar' }))
      expect(screen.queryByRole('complementary', { name: 'Detalle del nivel' })).not.toBeInTheDocument()
    })

    it('muestra el estado de carga y luego el de error con Reintentar', async () => {
      iniciarSesion(usuario('operario'))
      let intento = 0
      api({
        detalle: () => (intento++ === 0 ? Response.json({ detail: 'Nivel no encontrado' }, { status: 404 }) : Response.json(DETALLE)),
      })
      renderApp('/almacen/3d')
      fireEvent.click(await screen.findByRole('button', { name: 'Elegir nivel 6' }))
      const panel = await screen.findByRole('complementary', { name: 'Detalle del nivel' })
      expect(within(panel).getByText('Cargando detalle…')).toBeInTheDocument()
      expect(await within(panel).findByRole('alert')).toHaveTextContent('Nivel no encontrado')
      fireEvent.click(within(panel).getByRole('button', { name: 'Reintentar' }))
      expect(await within(panel).findByText('Zona A › Pasillo P1 › Estante E1 › Nivel 1')).toBeInTheDocument()
    })

    it('nivel vacío y sin movimientos muestran estados vacíos', async () => {
      iniciarSesion(usuario('operario'))
      api({ detalle: () => Response.json({ ...DETALLE, contenido: [], ultimos_movimientos: [], carga_kg: 0, carga_m3: 0, ocupacion_pct: 0 }) })
      renderApp('/almacen/3d')
      fireEvent.click(await screen.findByRole('button', { name: 'Elegir nivel 6' }))
      expect(await screen.findByText('Este nivel está vacío.')).toBeInTheDocument()
      expect(screen.getByText('Todavía no hay movimientos en este nivel.')).toBeInTheDocument()
    })
  })

  describe('búsqueda y ruta (AC-44, AC-67)', () => {
    it('escribir rápido pide una sola búsqueda; lista producto, total y ubicaciones; elegir resalta, dibuja la ruta y muestra los metros', async () => {
      iniciarSesion(usuario('operario'))
      const fn = api()
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      for (const t of ['fi', 'fil', 'filt', 'filtro']) escribir(t)
      const lista = await screen.findByRole('list', { name: 'Productos encontrados' })
      expect(within(lista).getByText('Filtro de aceite')).toBeInTheDocument()
      expect(within(lista).getByText('55 en total')).toBeInTheDocument()
      expect(within(lista).getByText(/Zona A › Pasillo P1 › Estante E1 › Nivel 1 · 40/)).toBeInTheDocument()
      expect(within(lista).getByText(/Zona B › Pasillo P2 › Estante E2 › Nivel 1 · 15/)).toBeInTheDocument()
      expect(pedidas(fn, '/almacen/buscar')).toEqual(['/api/v1/almacen/buscar?q=filtro'])

      fireEvent.click(within(lista).getByRole('button', { name: /Filtro de aceite/ }))
      const visor = await screen.findByTestId('visor')
      expect(visor).toHaveAttribute('data-resaltados', '6,20')
      // Por defecto, la ruta va al primer nivel y sale de la entrada.
      expect(await screen.findByText(/Ruta desde la entrada/)).toHaveTextContent('42,5 m')
      expect(pedidas(fn, '/almacen/ruta')).toEqual(['/api/v1/almacen/ruta?nivel_id=6'])
      await waitFor(() => expect(visor).toHaveAttribute('data-ruta', '[[0,12],[5,12],[5,10]]'))
      expect(screen.getByRole('list', { name: 'Leyenda de ocupación' })).toHaveTextContent('Ruta')
      expect(screen.queryByRole('list', { name: 'Productos encontrados' })).not.toBeInTheDocument()
    })

    it('si otro usuario vacía un nivel, el producto elegido, el resaltado y la ruta se actualizan solos', async () => {
      iniciarSesion(usuario('operario'))
      let ctl!: ReadableStreamDefaultController<Uint8Array>
      let niveles = [NIVEL_6, NIVEL_20]
      const fn = api({
        eventos: () => new Response(new ReadableStream<Uint8Array>({ start: (c) => { ctl = c } }), { status: 200 }),
        buscar: () => Response.json(niveles.length ? [{ ...FILTRO, niveles }] : []),
      })
      const emitir = () => ctl.enqueue(new TextEncoder().encode('event: inventario\ndata: {"niveles":[6]}\n\n'))
      renderApp('/almacen/3d')
      const visor = await screen.findByTestId('visor')
      escribir('filtro')
      fireEvent.click(await screen.findByRole('button', { name: /Filtro de aceite/ }))
      await waitFor(() => expect(visor).toHaveAttribute('data-resaltados', '6,20'))
      expect(pedidas(fn, '/almacen/buscar')).toHaveLength(1) // elegir no repite la búsqueda

      niveles = [NIVEL_20]
      emitir()
      await waitFor(() => expect(visor).toHaveAttribute('data-resaltados', '20'))
      expect(screen.getByRole('region', { name: 'Producto elegido' })).toHaveTextContent('15 en total')
      await waitFor(() => expect(pedidas(fn, '/almacen/ruta').at(-1)).toContain('nivel_id=20'))

      niveles = []
      emitir()
      expect(await screen.findByText('Este producto no tiene stock en el almacén.')).toBeInTheDocument()
      expect(visor).toHaveAttribute('data-resaltados', '')
    })

    it('con varios niveles se puede cambiar el destino de la ruta', async () => {
      iniciarSesion(usuario('supervisor'))
      const fn = api({ ruta: (p) => (p.get('nivel_id') === '20' ? rutaOk([[0, 12], [20, 12]], 18) : rutaOk()) })
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      escribir('filtro')
      fireEvent.click(await screen.findByRole('button', { name: /Filtro de aceite/ }))
      const grupo = await screen.findByRole('group', { name: 'Ruta hacia' })
      expect(within(grupo).getByRole('radio', { name: /Zona A/ })).toBeChecked()
      fireEvent.click(within(grupo).getByRole('radio', { name: /Zona B/ }))
      expect(await screen.findByText(/Ruta desde la entrada/)).toHaveTextContent('18 m')
      await waitFor(() => expect(screen.getByTestId('visor')).toHaveAttribute('data-ruta', '[[0,12],[20,12]]'))
      expect(pedidas(fn, '/almacen/ruta').at(-1)).toBe('/api/v1/almacen/ruta?nivel_id=20')
      // Los niveles resaltados siguen siendo todos los del producto.
      expect(screen.getByTestId('visor')).toHaveAttribute('data-resaltados', '6,20')
    })

    it('Enter elige directamente si hay un solo producto, sin esperar la pausa de escritura', async () => {
      iniciarSesion(usuario('operario'))
      const fn = api()
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      escribir('bujía')
      fireEvent.submit(screen.getByRole('search'))
      await waitFor(() => expect(screen.getByTestId('visor')).toHaveAttribute('data-resaltados', '20'))
      expect(screen.getByRole('region', { name: 'Producto elegido' })).toHaveTextContent('Bujía iridio')
      expect(screen.queryByRole('list', { name: 'Productos encontrados' })).not.toBeInTheDocument()
      expect(pedidas(fn, '/almacen/buscar')).toHaveLength(1)
    })

    it('Enter con varios productos no elige ninguno', async () => {
      iniciarSesion(usuario('operario'))
      api({ buscar: () => Response.json([FILTRO, BUJIA]) })
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      escribir('a')
      escribir('ac')
      fireEvent.submit(screen.getByRole('search'))
      expect(await screen.findByRole('list', { name: 'Productos encontrados' })).toBeInTheDocument()
      expect(screen.getByTestId('visor')).toHaveAttribute('data-resaltados', '')
    })

    it('un producto que no está en el almacén lo dice y quita lo resaltado', async () => {
      iniciarSesion(usuario('operario'))
      api()
      renderApp('/almacen/3d?niveles=6')
      expect(await screen.findByTestId('visor')).toHaveAttribute('data-resaltados', '6')
      escribir('zzz')
      expect(await screen.findByText('“zzz” no está en el almacén.')).toBeInTheDocument()
      await waitFor(() => expect(screen.getByTestId('visor')).toHaveAttribute('data-resaltados', ''))
      expect(screen.queryByText(/Resaltando/)).not.toBeInTheDocument()
    })

    it('una respuesta vieja no pisa a la nueva', async () => {
      iniciarSesion(usuario('operario'))
      let soltarViejo: (r: Response) => void = () => undefined
      const viejo = new Promise<Response>((r) => { soltarViejo = r })
      api({ buscar: (q) => (q === 'filtro' ? viejo : Response.json([BUJIA])) })
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      escribir('filtro')
      // La petición de "filtro" sale tras la pausa de escritura y queda sin respuesta; el usuario cambia a "bujía".
      await new Promise((r) => setTimeout(r, 350))
      escribir('bujía')
      const lista = await screen.findByRole('list', { name: 'Productos encontrados' })
      expect(within(lista).getByText('Bujía iridio')).toBeInTheDocument()
      soltarViejo(Response.json([FILTRO]))
      await new Promise((r) => setTimeout(r, 50))
      expect(within(screen.getByRole('list', { name: 'Productos encontrados' })).queryByText('Filtro de aceite')).not.toBeInTheDocument()
    })

    it('sin camino: resalta, no dibuja la ruta y muestra el mensaje del backend (AC-67)', async () => {
      iniciarSesion(usuario('operario'))
      api({ ruta: () => Response.json({ encontrada: false, motivo: 'sin_camino', puntos: [], longitud_m: null, mensaje: 'No se encontró una ruta por los pasillos' }) })
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      escribir('bujía')
      fireEvent.click(await screen.findByRole('button', { name: /Bujía iridio/ }))
      expect(await screen.findByText('No se encontró una ruta por los pasillos')).toBeInTheDocument()
      const visor = screen.getByTestId('visor')
      expect(visor).toHaveAttribute('data-resaltados', '20')
      expect(visor).toHaveAttribute('data-ruta', '')
      expect(screen.getByRole('list', { name: 'Leyenda de ocupación' })).not.toHaveTextContent('Ruta')
    })

    it('un error al calcular la ruta se muestra y se puede reintentar', async () => {
      iniciarSesion(usuario('operario'))
      let intento = 0
      api({ ruta: () => (intento++ === 0 ? Response.json({ detail: 'Nivel 20 no encontrado' }, { status: 404 }) : rutaOk()) })
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      escribir('bujía')
      fireEvent.click(await screen.findByRole('button', { name: /Bujía iridio/ }))
      expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo calcular la ruta: Nivel 20 no encontrado')
      fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }))
      expect(await screen.findByText(/Ruta desde la entrada/)).toBeInTheDocument()
    })

    it('"Estoy aquí" usa el nivel del panel como origen y se vuelve a la entrada', async () => {
      iniciarSesion(usuario('consulta'))
      const fn = api({ ruta: (p) => (p.get('desde_nivel_id') ? rutaOk([[5, 10], [20, 12]], 14.5) : rutaOk()) })
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      escribir('bujía')
      fireEvent.click(await screen.findByRole('button', { name: /Bujía iridio/ }))
      await screen.findByText(/Ruta desde la entrada/)
      fireEvent.click(screen.getByRole('button', { name: 'Elegir nivel 6' }))
      const panel = await screen.findByRole('complementary', { name: 'Detalle del nivel' })
      await within(panel).findByText('Zona A › Pasillo P1 › Estante E1 › Nivel 1')
      fireEvent.click(within(panel).getByRole('button', { name: 'Estoy aquí' }))
      expect(await screen.findByText(/Ruta desde Zona A/)).toHaveTextContent('14,5 m')
      expect(pedidas(fn, '/almacen/ruta').at(-1)).toBe('/api/v1/almacen/ruta?nivel_id=20&desde_nivel_id=6')
      expect(within(panel).getByText('Este nivel es el origen de la ruta.')).toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Volver a la entrada' }))
      expect(await screen.findByText(/Ruta desde la entrada/)).toHaveTextContent('42,5 m')
      expect(pedidas(fn, '/almacen/ruta').at(-1)).toBe('/api/v1/almacen/ruta?nivel_id=20')
    })

    it('si el origen y el destino son el mismo nivel no pide ruta', async () => {
      iniciarSesion(usuario('operario'))
      const fn = api()
      renderApp('/almacen/3d?niveles=6')
      fireEvent.click(await screen.findByRole('button', { name: 'Elegir nivel 6' }))
      await waitFor(() => expect(pedidas(fn, '/almacen/ruta')).toHaveLength(1))
      fireEvent.click(await screen.findByRole('button', { name: 'Estoy aquí' }))
      expect(await screen.findByText('Ya estás en este nivel.')).toBeInTheDocument()
      expect(pedidas(fn, '/almacen/ruta')).toHaveLength(1)
    })

    it('?niveles= con un solo nivel dibuja también la ruta; con varios, no', async () => {
      iniciarSesion(usuario('operario'))
      const fn = api()
      const { unmount } = renderApp('/almacen/3d?niveles=6')
      expect(await screen.findByText(/Ruta desde la entrada/)).toBeInTheDocument()
      await waitFor(() => expect(screen.getByTestId('visor')).toHaveAttribute('data-ruta', '[[0,12],[5,12],[5,10]]'))
      unmount()
      fn.mockClear()
      renderApp('/almacen/3d?niveles=6,20')
      await screen.findByText('Resaltando 2 niveles en el almacén.')
      expect(pedidas(fn, '/almacen/ruta')).toHaveLength(0)
      expect(screen.getByTestId('visor')).toHaveAttribute('data-ruta', '')
    })

    it('buscar reemplaza el resaltado de ?niveles= y Limpiar lo quita todo', async () => {
      iniciarSesion(usuario('operario'))
      api()
      renderApp('/almacen/3d?niveles=6,7')
      await screen.findByText('Resaltando 2 niveles en el almacén.')
      escribir('bujía')
      fireEvent.click(await screen.findByRole('button', { name: /Bujía iridio/ }))
      await waitFor(() => expect(screen.getByTestId('visor')).toHaveAttribute('data-resaltados', '20'))
      expect(screen.queryByText(/Resaltando/)).not.toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Limpiar' }))
      await waitFor(() => expect(screen.getByTestId('visor')).toHaveAttribute('data-resaltados', ''))
      expect(screen.getByTestId('visor')).toHaveAttribute('data-ruta', '')
      expect(screen.getByRole('searchbox', { name: /Buscar producto/ })).toHaveValue('')
      expect(screen.queryByRole('region', { name: 'Producto elegido' })).not.toBeInTheDocument()
    })

    it('si la búsqueda falla muestra el error con Reintentar', async () => {
      iniciarSesion(usuario('operario'))
      let intento = 0
      api({ buscar: () => (intento++ === 0 ? Response.json({ detail: 'Error interno' }, { status: 500 }) : Response.json([BUJIA])) })
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      escribir('bujía')
      expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo buscar en el almacén.')
      fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }))
      expect(await screen.findByRole('button', { name: /Bujía iridio/ })).toBeInTheDocument()
    })
  })

  describe('roles', () => {
    it('consulta ve el 3D y el panel sin botones de acción y no pide la sincronización (403)', async () => {
      iniciarSesion(usuario('consulta'))
      const fn = api()
      renderApp('/almacen/3d')
      fireEvent.click(await screen.findByRole('button', { name: 'Elegir nivel 6' }))
      const panel = await screen.findByRole('complementary', { name: 'Detalle del nivel' })
      await within(panel).findByText('Zona A › Pasillo P1 › Estante E1 › Nivel 1')
      // Los botones del menú, "Cerrar", "Estoy aquí" (solo lee: fija el origen de la ruta) y el marcador del visor:
      // nada de registrar, ajustar, mover, publicar ni generar.
      const botones = screen.getAllByRole('button').map((b) => b.getAttribute('aria-label') ?? b.textContent)
      expect(botones.sort()).toEqual(['Abrir menú', 'Cerrar menú', 'Expandir menú', 'Cerrar', 'Cerrar sesión', 'Elegir nivel 6', 'Estoy aquí'].sort())
      expect(screen.queryByRole('link', { name: /Registrar movimiento|Revisión del modelo 3D|Usuarios/ })).not.toBeInTheDocument()
      expect(pidio(fn, '/layout/sincronizacion')).toBe(false)
    })

    it('el admin ve el aviso de layout desactualizado con el enlace a la revisión', async () => {
      iniciarSesion(usuario('admin'))
      api()
      renderApp('/almacen/3d')
      const aviso = await screen.findByRole('alert')
      expect(aviso).toHaveTextContent('Layout desactualizado: genera uno nuevo')
      expect(within(aviso).getByRole('link', { name: /revisión del modelo 3D/i })).toHaveAttribute('href', '/almacen/revision')
    })

    it('supervisor y operario no ven el aviso ni piden la sincronización', async () => {
      iniciarSesion(usuario('supervisor'))
      const fn = api()
      renderApp('/almacen/3d')
      await screen.findByTestId('visor')
      expect(screen.queryByText('Layout desactualizado: genera uno nuevo')).not.toBeInTheDocument()
      expect(pidio(fn, '/layout/sincronizacion')).toBe(false)
    })
  })
})
