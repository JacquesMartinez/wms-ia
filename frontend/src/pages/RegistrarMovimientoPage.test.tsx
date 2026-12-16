import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LAYOUT_PRUEBA } from '../almacen3d/fixtures'
import type { Visor3DProps } from '../almacen3d/Visor3D'
import type { Sugerencia } from '../api/ia'
import type { LayoutOut } from '../api/layout'
import { DASH_VACIO, iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

// jsdom no tiene WebGL: el visor (carga diferida) se simula con un marcador que expone lo que recibe.
vi.mock('../almacen3d/Visor3D', () => ({
  default: (p: Visor3DProps) => (
    <div
      data-testid="visor"
      data-sugeridos={(p.sugeridos ?? []).map((n) => `${n.nivelId}:${n.orden}`).join(',')}
      data-enfocado={p.enfocado ?? ''}
      data-resaltados={(p.resaltados ?? []).join(',')}
      data-colores={p.estado?.niveles.map((n) => `${n.nivel_id}:${n.color}`).join(',') ?? ''}
    >
      {[6, 20, 21, 7].map((id) => (
        <button key={id} type="button" onClick={() => p.onSeleccionar?.(id)}>Nivel {id} en 3D</button>
      ))}
    </div>
  ),
}))

const LAYOUT_OUT: LayoutOut = {
  id: 4, version: 3, estado: 'publicado', layout: LAYOUT_PRUEBA, valido: true, errores: [], advertencias: [], origen: 'determinista',
  creado_en: '2026-12-16T10:00:00Z', publicado_en: '2026-12-16T10:00:00Z',
}

const PRODUCTO = { id: 5, sku: 'FIL-01', nombre: 'Filtro de aceite', unidad_medida: 'un', permite_decimales: false, stock_total: 10 }
const NIVELES = [
  { id: 6, ruta: 'Zona A › Pasillo 1 › Estante 1 › Nivel 1', activo: true },
  { id: 20, ruta: 'Zona B › Pasillo 2 › Estante 3 › Nivel 1', activo: true },
]

function sugerencia(extra: Partial<Sugerencia> = {}): Sugerencia {
  return {
    id: 9, producto: { id: 5, sku: 'FIL-01', nombre: 'Filtro de aceite' }, cantidad: 4, origen_nivel_id: null,
    estado: 'pendiente', consulta_id: 1, fuente: 'llm', nivel_confirmado_id: null, mensaje: null,
    propuestas: [
      { nivel_id: 6, ruta: NIVELES[0].ruta, orden: 1, justificacion: 'Cerca de la entrada', ocupacion_resultante_pct: 42.5 },
      { nivel_id: 20, ruta: NIVELES[1].ruta, orden: 2, justificacion: 'Mismo producto en el estante', ocupacion_resultante_pct: 55 },
      { nivel_id: 21, ruta: 'Zona B › Pasillo 2 › Estante 3 › Nivel 2', orden: 3, justificacion: 'Hueco libre', ocupacion_resultante_pct: 60 },
    ],
    ...extra,
  }
}

function estadoAlmacen(color: 'verde' | 'amarillo', pct: number) {
  return {
    generado_en: '2026-12-16T10:00:00Z',
    layout_version: 3,
    niveles: [
      { nivel_id: 6, carga_kg: 100, carga_m3: 1, ocupacion_pct: 40, color: 'verde' },
      { nivel_id: 20, carga_kg: 100, carga_m3: 1, ocupacion_pct: pct, color },
    ],
  }
}

function api(opciones: { sug?: Sugerencia; sugerir?: () => Promise<Response>; registro?: Response; layout?: unknown } = {}) {
  let confirmado = false
  return mockFetch((url, init) => {
    if (url.endsWith('/almacen/eventos')) return new Response(new ReadableStream<Uint8Array>({ start() {} }), { status: 200 })
    if (url.endsWith('/almacen/layout')) return Response.json(opciones.layout ?? { publicado: true, layout: LAYOUT_OUT, mensaje: null })
    if (url.endsWith('/almacen/estado')) return Response.json(confirmado ? estadoAlmacen('amarillo', 72.5) : estadoAlmacen('verde', 50))
    if (url.endsWith('/ubicaciones/arbol')) return Response.json([])
    if (url.includes('/confirmar')) confirmado = true
    if (url.includes('/productos?')) return Response.json({ items: [PRODUCTO], total: 1, pagina: 1, tamano: 8 })
    if (url.includes('/ubicaciones/niveles')) return Response.json(NIVELES)
    if (url.includes('/ia/sugerir-ubicacion') && opciones.sugerir) return opciones.sugerir()
    if (url.includes('/ia/sugerir-ubicacion')) return Response.json(opciones.sug ?? sugerencia(), { status: 201 })
    if (url.includes('/confirmar')) return Response.json({ id: 77, tipo: 'ENTRADA' }, { status: 201 })
    if (url.includes('/ignorar')) return Response.json(sugerencia({ estado: 'ignorada', propuestas: [] }))
    if (url.endsWith('/movimientos') && init?.method === 'POST') return opciones.registro ?? Response.json({ id: 50 }, { status: 201 })
    if (url.includes('/dashboard')) return Response.json(DASH_VACIO)
    return undefined
  })
}

const llamadas = (fn: ReturnType<typeof mockFetch>, parte: string) => fn.mock.calls.filter((c) => c[0].includes(parte))

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

async function prepararEntrada() {
  fireEvent.change(await screen.findByLabelText(/Producto/), { target: { value: 'filtro' } })
  fireEvent.click(await screen.findByRole('button', { name: /FIL-01/ }))
  fireEvent.change(screen.getByLabelText(/Cantidad/), { target: { value: '4' } })
}

describe('RegistrarMovimientoPage', () => {
  it('consulta no ve el menú y ve Acceso denegado por URL', async () => {
    iniciarSesion(usuario('consulta'))
    api()
    renderApp('/movimientos/nuevo')
    expect(await screen.findByText(/denegado/i)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Registrar movimiento' })).not.toBeInTheDocument()
  })

  it('el operario ve la entrada de menú', async () => {
    iniciarSesion(usuario('operario'))
    api()
    renderApp('/movimientos/nuevo')
    expect(await screen.findByRole('link', { name: 'Registrar movimiento' })).toBeInTheDocument()
  })

  it('sugerir muestra 3 tarjetas con justificación y fuente', async () => {
    iniciarSesion(usuario('operario'))
    api()
    renderApp('/movimientos/nuevo')
    await prepararEntrada()
    fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
    const region = await screen.findByRole('region', { name: 'Sugerencias de ubicación' })
    expect(within(region).getAllByRole('listitem')).toHaveLength(3)
    expect(within(region).getByText('Cerca de la entrada')).toBeInTheDocument()
    expect(within(region).getByText('Sugerencia de la IA')).toBeInTheDocument()
  })

  it('Confirmar llama al endpoint con el nivel elegido', async () => {
    iniciarSesion(usuario('operario'))
    const fn = api()
    renderApp('/movimientos/nuevo')
    await prepararEntrada()
    fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
    fireEvent.click(await screen.findByRole('button', { name: `Confirmar ${NIVELES[1].ruta}` }))
    expect(await screen.findByText('Movimiento #77 registrado')).toBeInTheDocument()
    const c = llamadas(fn, '/ia/sugerencias/9/confirmar')[0]
    expect(JSON.parse((c[1] as RequestInit).body as string)).toEqual({ nivel_id: 20 })
  })

  it('si se cambia la cantidad mientras la IA responde, la sugerencia tardía no se puede confirmar', async () => {
    iniciarSesion(usuario('operario'))
    let responder!: (r: Response) => void
    api({ sugerir: () => new Promise<Response>((ok) => { responder = ok }) })
    renderApp('/movimientos/nuevo')
    await prepararEntrada()
    fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
    await screen.findByText(/La IA está buscando/)
    fireEvent.change(screen.getByLabelText(/Cantidad/), { target: { value: '400' } })
    responder(Response.json(sugerencia(), { status: 201 }))
    expect(await screen.findByText(/Vuelve a pedir la sugerencia/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Confirmar / })).not.toBeInTheDocument()
  })

  it('Ignorar no crea el movimiento y cierra las tarjetas', async () => {
    iniciarSesion(usuario('operario'))
    const fn = api()
    renderApp('/movimientos/nuevo')
    await prepararEntrada()
    fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
    await screen.findByRole('region', { name: 'Sugerencias de ubicación' })
    fireEvent.click(screen.getByRole('button', { name: 'Ignorar' }))
    await waitFor(() => expect(screen.queryByRole('region', { name: 'Sugerencias de ubicación' })).not.toBeInTheDocument())
    expect(llamadas(fn, '/ia/sugerencias/9/ignorar')).toHaveLength(1)
    expect(llamadas(fn, '/confirmar')).toHaveLength(0)
    expect(fn.mock.calls.filter((c) => c[0].endsWith('/movimientos'))).toHaveLength(0)
  })

  it('muestra el mensaje cuando no hay propuestas', async () => {
    iniciarSesion(usuario('supervisor'))
    api({ sug: sugerencia({ propuestas: [], mensaje: 'Ningún nivel tiene capacidad para 4 unidades' }) })
    renderApp('/movimientos/nuevo')
    await prepararEntrada()
    fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
    expect(await screen.findByText('Ningún nivel tiene capacidad para 4 unidades')).toBeInTheDocument()
  })

  it('muestra el error 400 del registro manual', async () => {
    iniciarSesion(usuario('operario'))
    api({ registro: Response.json({ detail: 'Capacidad del nivel superada (kg)' }, { status: 400 }) })
    renderApp('/movimientos/nuevo')
    await prepararEntrada()
    fireEvent.change(await screen.findByLabelText('Destino'), { target: { value: '6' } })
    fireEvent.click(screen.getByRole('button', { name: 'Registrar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Capacidad del nivel superada (kg)')
  })

  it('registro manual correcto envía tipo, producto y destino', async () => {
    iniciarSesion(usuario('operario'))
    const fn = api()
    renderApp('/movimientos/nuevo')
    await prepararEntrada()
    fireEvent.change(await screen.findByLabelText('Destino'), { target: { value: '6' } })
    fireEvent.click(screen.getByRole('button', { name: 'Registrar' }))
    expect(await screen.findByText('Movimiento #50 registrado')).toBeInTheDocument()
    const c = fn.mock.calls.filter((x) => x[0].endsWith('/movimientos'))[0]
    expect(JSON.parse((c[1] as RequestInit).body as string)).toEqual({ tipo: 'ENTRADA', producto_id: 5, cantidad: 4, destino_nivel_id: 6 })
  })
  describe('visor 3D de las sugerencias (AC-46, RN-07)', () => {
    async function sugerirConVisor(rol: 'operario' | 'supervisor' = 'operario') {
      iniciarSesion(usuario(rol))
      const fn = api()
      renderApp('/movimientos/nuevo')
      await prepararEntrada()
      expect(screen.queryByTestId('visor')).not.toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
      const visor = await screen.findByTestId('visor')
      return { fn, visor }
    }

    it('al llegar la sugerencia muestra el visor con los 3 niveles numerados como las tarjetas y no crea ningún movimiento', async () => {
      const { fn, visor } = await sugerirConVisor()
      expect(visor).toHaveAttribute('data-sugeridos', '6:1,20:2,21:3')
      // No se usa el resaltado de búsqueda: el estilo de la sugerencia es otro (AC-46).
      expect(visor).toHaveAttribute('data-resaltados', '')
      const region = screen.getByRole('region', { name: 'Sugerencias de ubicación' })
      const tarjetas = within(region).getAllByRole('listitem')
      expect(tarjetas.map((t) => within(t).getByLabelText(/Ubicación \d/).textContent)).toEqual(['1', '2', '3'])
      expect(tarjetas.map((t) => t.getAttribute('data-nivel-id'))).toEqual(['6', '20', '21'])
      expect(region).toHaveAttribute('data-sugerencia-id', '9')
      expect(screen.getByRole('list', { name: 'Leyenda de ocupación' })).toHaveTextContent('Sugerido por la IA')
      expect(llamadas(fn, '/confirmar')).toHaveLength(0)
      expect(fn.mock.calls.filter((c) => c[0].endsWith('/movimientos'))).toHaveLength(0)
    })

    it('pasar por una tarjeta o enfocarla destaca su nivel; un clic en el nivel del 3D destaca su tarjeta', async () => {
      const { visor } = await sugerirConVisor()
      const region = screen.getByRole('region', { name: 'Sugerencias de ubicación' })
      const [, segunda, tercera] = within(region).getAllByRole('listitem')
      fireEvent.mouseEnter(segunda)
      expect(visor).toHaveAttribute('data-enfocado', '20')
      expect(segunda).toHaveAttribute('data-enfocada', 'true')
      fireEvent.mouseLeave(segunda)
      expect(visor).toHaveAttribute('data-enfocado', '')
      expect(segunda).not.toHaveAttribute('data-enfocada')
      // Con teclado: el foco de "Confirmar" sube hasta la tarjeta.
      fireEvent.focus(within(tercera).getByRole('button', { name: /Confirmar/ }))
      expect(visor).toHaveAttribute('data-enfocado', '21')
      fireEvent.blur(within(tercera).getByRole('button', { name: /Confirmar/ }))
      // Clic en un nivel sugerido del 3D.
      fireEvent.click(screen.getByRole('button', { name: 'Nivel 21 en 3D' }))
      expect(tercera).toHaveAttribute('data-enfocada', 'true')
      expect(visor).toHaveAttribute('data-enfocado', '21')
      // Un nivel que no es sugerencia no cambia nada.
      fireEvent.click(screen.getByRole('button', { name: 'Nivel 7 en 3D' }))
      expect(tercera).toHaveAttribute('data-enfocada', 'true')
    })

    it('tras confirmar, el visor sigue abierto y muestra el cambio de color y la ocupación nueva hasta cerrarlo', async () => {
      const { fn, visor } = await sugerirConVisor()
      await waitFor(() => expect(visor).toHaveAttribute('data-colores', '6:verde,20:verde'))
      fireEvent.click(screen.getByRole('button', { name: `Confirmar ${NIVELES[1].ruta}` }))
      expect(await screen.findByText('Movimiento #77 registrado')).toBeInTheDocument()
      // Las tarjetas se van; el visor no: sigue con el nivel confirmado destacado y el color nuevo.
      expect(screen.queryByRole('region', { name: 'Sugerencias de ubicación' })).not.toBeInTheDocument()
      const igual = screen.getByTestId('visor')
      expect(igual).toBe(visor)
      expect(igual).toHaveAttribute('data-sugeridos', '20:2')
      expect(igual).toHaveAttribute('data-enfocado', '20')
      await waitFor(() => expect(igual).toHaveAttribute('data-colores', '6:verde,20:amarillo'))
      expect(await screen.findByText(/Así quedó Zona B › Pasillo 2 › Estante 3 › Nivel 1/)).toHaveTextContent('72,5 %')
      expect(llamadas(fn, '/almacen/estado').length).toBeGreaterThanOrEqual(2)
      fireEvent.click(screen.getByRole('button', { name: 'Cerrar vista 3D' }))
      expect(screen.queryByTestId('visor')).not.toBeInTheDocument()
    })

    it('Ignorar, cambiar la cantidad o el tipo cierran el visor', async () => {
      const { visor } = await sugerirConVisor()
      fireEvent.click(screen.getByRole('button', { name: 'Ignorar' }))
      await waitFor(() => expect(visor).not.toBeInTheDocument())
      fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
      await screen.findByTestId('visor')
      fireEvent.change(screen.getByLabelText(/Cantidad/), { target: { value: '5' } })
      expect(screen.queryByTestId('visor')).not.toBeInTheDocument()
    })

    it('sin modelo 3D publicado muestra el aviso y las tarjetas siguen funcionando', async () => {
      iniciarSesion(usuario('operario'))
      api({ layout: { publicado: false, layout: null, mensaje: 'Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta.' } })
      renderApp('/movimientos/nuevo')
      await prepararEntrada()
      fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
      expect(await screen.findByText(/Aún no hay un modelo 3D publicado/)).toBeInTheDocument()
      expect(screen.queryByTestId('visor')).not.toBeInTheDocument()
      expect(screen.getAllByRole('button', { name: /^Confirmar / })).toHaveLength(3)
    })

    it('avisa si una ubicación sugerida no está en el modelo 3D publicado', async () => {
      iniciarSesion(usuario('operario'))
      const s = sugerencia()
      api({ sug: { ...s, propuestas: [s.propuestas[0], { ...s.propuestas[1], nivel_id: 999 }, s.propuestas[2]] } })
      renderApp('/movimientos/nuevo')
      await prepararEntrada()
      fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
      expect(await screen.findByText(/La ubicación 2 no aparece en el modelo 3D publicado/)).toBeInTheDocument()
    })

    it('sin propuestas no hay visor', async () => {
      iniciarSesion(usuario('supervisor'))
      api({ sug: sugerencia({ propuestas: [], mensaje: 'Ningún nivel tiene capacidad para 4 unidades' }) })
      renderApp('/movimientos/nuevo')
      await prepararEntrada()
      fireEvent.click(screen.getByRole('button', { name: 'Sugerir con IA' }))
      await screen.findByText('Ningún nivel tiene capacidad para 4 unidades')
      expect(screen.queryByTestId('visor')).not.toBeInTheDocument()
    })
  })
})
