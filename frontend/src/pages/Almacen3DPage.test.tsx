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
}

function api(e: Escenario = {}) {
  return mockFetch((url) => {
    if (url.endsWith('/almacen/eventos')) return new Response(new ReadableStream<Uint8Array>({ start() {} }), { status: 200 })
    if (url.endsWith('/almacen/layout')) return Response.json(e.layout ?? { publicado: true, layout: LAYOUT, mensaje: null })
    if (url.endsWith('/almacen/estado')) return Response.json(ESTADO)
    if (url.endsWith('/almacen/layout/sincronizacion')) return Response.json(SYNC)
    if (url.endsWith('/ubicaciones/arbol')) return Response.json([])
    if (url.endsWith('/ubicaciones/niveles/6')) return e.detalle ? e.detalle() : Response.json(DETALLE)
    return undefined
  })
}

const pidio = (fn: ReturnType<typeof mockFetch>, parte: string) => fn.mock.calls.some((c) => c[0].includes(parte))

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
      expect(within(panel).getByText('Filtro de aceite')).toBeInTheDocument()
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

  describe('roles', () => {
    it('consulta ve el 3D y el panel sin botones de acción y no pide la sincronización (403)', async () => {
      iniciarSesion(usuario('consulta'))
      const fn = api()
      renderApp('/almacen/3d')
      fireEvent.click(await screen.findByRole('button', { name: 'Elegir nivel 6' }))
      const panel = await screen.findByRole('complementary', { name: 'Detalle del nivel' })
      await within(panel).findByText('Zona A › Pasillo P1 › Estante E1 › Nivel 1')
      // Solo "Cerrar" y el marcador del visor: nada de registrar, ajustar, mover, publicar ni generar.
      const botones = screen.getAllByRole('button').map((b) => b.textContent)
      expect(botones.sort()).toEqual(['Cerrar', 'Cerrar sesión', 'Elegir nivel 6'].sort())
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
