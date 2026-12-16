import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { LayoutOut, ProblemaLayout, Sincronizacion } from '../api/layout'
import type { Visor3DProps } from '../almacen3d/Visor3D'
import { DASH_VACIO, iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

// jsdom no tiene WebGL: el visor se simula con un marcador que expone lo que recibe.
vi.mock('../almacen3d/Visor3D', () => ({
  default: (p: Visor3DProps) => (
    <div data-testid="visor" data-version={p.layout.version} data-estado={p.estado ? 'con-estado' : 'sin-estado'} />
  ),
}))

const JSON_LAYOUT = { version: 1, almacen: { largo: 30, ancho: 20, alto: 6, entrada: { x: 0, z: 0 } }, zonas: [], pasillos: [], estantes: [] }

function lay(extra: Partial<LayoutOut> = {}): LayoutOut {
  return {
    id: 2, version: 2, estado: 'borrador', layout: JSON_LAYOUT, valido: true, errores: [], advertencias: [], origen: 'ia',
    creado_en: '2026-12-16T10:00:00Z', publicado_en: null, ...extra,
  }
}
const PUB = lay({ id: 1, version: 1, estado: 'publicado', origen: 'determinista', publicado_en: '2026-12-15T10:00:00Z' })
const problema = (codigo: string, extra: Partial<ProblemaLayout> = {}): ProblemaLayout => ({
  codigo, mensaje: `Mensaje ${codigo}`, nivel_id: null, estante_id: null, pasillo_id: null, zona_id: null, ...extra,
})
const SYNC_OK: Sincronizacion = { publicado: true, desactualizado: false, niveles_faltantes: [], niveles_sobrantes: [], estructura_cambiada: false, mensaje: null }

interface Escenario {
  sync?: Sincronizacion
  borrador?: LayoutOut | null
  propuesta?: () => Promise<Response>
  publicar?: Response
}

function api(e: Escenario = {}) {
  let borrador = e.borrador === undefined ? null : e.borrador
  return mockFetch((url, init) => {
    const m = init?.method ?? 'GET'
    if (url.includes('/almacen/layout/sincronizacion')) return Response.json(e.sync ?? SYNC_OK)
    if (url.includes('/almacen/layout/versiones')) {
      return Response.json({ items: [{ id: 1, version: 1, estado: 'publicado', origen: 'determinista', creado_en: '2026-12-15T10:00:00Z', publicado_en: null }, { id: 0, version: 0, estado: 'archivado', origen: 'manual', creado_en: '2026-12-14T10:00:00Z', publicado_en: null }], total: 2, pagina: 1, tamano: 10 })
    }
    if (url.endsWith('/almacen/layout/propuesta')) return e.propuesta ? e.propuesta() : Response.json(lay(), { status: 201 })
    if (url.endsWith('/borrador/publicar')) return e.publicar ?? Response.json({ ...lay(), estado: 'publicado' })
    if (url.endsWith('/almacen/layout/borrador')) {
      if (m === 'DELETE') {
        borrador = null
        return new Response(null, { status: 204 })
      }
      return borrador ? Response.json(borrador) : Response.json({ detail: 'No hay un borrador de layout' }, { status: 404 })
    }
    if (url.endsWith('/almacen/layout/1')) return Response.json(PUB)
    if (url.endsWith('/almacen/layout')) return Response.json({ publicado: true, layout: PUB, mensaje: null })
    if (url.includes('/dashboard')) return Response.json(DASH_VACIO)
    return undefined
  })
}

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('RevisionLayoutPage', () => {
  it('un no-admin no ve el menú y ve Acceso denegado', async () => {
    iniciarSesion(usuario('supervisor'))
    api()
    renderApp('/almacen/revision')
    expect(await screen.findByText(/denegado/i)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Revisión del modelo 3D' })).not.toBeInTheDocument()
  })

  it('el admin ve el menú y la tarjeta del publicado', async () => {
    iniciarSesion(usuario('admin'))
    api()
    renderApp('/almacen/revision')
    expect(await screen.findByRole('link', { name: 'Revisión del modelo 3D' })).toBeInTheDocument()
    const t = await screen.findByRole('article', { name: 'Layout publicado' })
    expect(within(t).getByText('v1')).toBeInTheDocument()
    expect(within(t).getByText('Determinista')).toBeInTheDocument()
  })

  it('muestra el banner de layout desactualizado con el mensaje exacto', async () => {
    iniciarSesion(usuario('admin'))
    api({ sync: { ...SYNC_OK, desactualizado: true, estructura_cambiada: true, mensaje: 'Layout desactualizado: genera uno nuevo' } })
    renderApp('/almacen/revision')
    expect(await screen.findByText('Layout desactualizado: genera uno nuevo')).toBeInTheDocument()
  })

  it('un borrador con errores muestra errores y advertencias y deshabilita Publicar', async () => {
    iniciarSesion(usuario('admin'))
    api({ borrador: lay({ valido: false, errores: [problema('SOLAPE_ESTANTES', { estante_id: 4 })], advertencias: [problema('PASILLO_ANGOSTO', { pasillo_id: 2 })] }) })
    renderApp('/almacen/revision')
    const err = await screen.findByRole('region', { name: 'Errores' })
    expect(err).toHaveTextContent('SOLAPE_ESTANTES')
    expect(err).toHaveTextContent('estante 4')
    expect(screen.getByRole('region', { name: 'Advertencias' })).toHaveTextContent('PASILLO_ANGOSTO')
    expect(screen.getByRole('button', { name: 'Publicar' })).toBeDisabled()
    expect(screen.queryByText('Vista 3D disponible en el visor (PR 14)')).not.toBeInTheDocument()
  })

  it('el borrador se muestra en el visor 3D, sin colores de ocupación', async () => {
    iniciarSesion(usuario('admin'))
    api({ borrador: lay({ layout: { ...JSON_LAYOUT, version: 2 } }) })
    renderApp('/almacen/revision')
    const vista = await screen.findByRole('region', { name: 'Vista 3D del borrador' })
    const visor = await within(vista).findByTestId('visor')
    expect(visor).toHaveAttribute('data-version', '2')
    expect(visor).toHaveAttribute('data-estado', 'sin-estado')
  })

  it('sin borrador no se monta el visor', async () => {
    iniciarSesion(usuario('admin'))
    api()
    renderApp('/almacen/revision')
    await screen.findByText(/No hay un borrador/)
    expect(screen.queryByTestId('visor')).not.toBeInTheDocument()
  })

  it('un borrador válido se publica', async () => {
    iniciarSesion(usuario('admin'))
    const fn = api({ borrador: lay() })
    renderApp('/almacen/revision')
    fireEvent.click(await screen.findByRole('button', { name: 'Publicar' }))
    expect(await screen.findByText('Layout v2 publicado')).toBeInTheDocument()
    expect(fn.mock.calls.some((c) => c[0].endsWith('/borrador/publicar') && (c[1] as RequestInit).method === 'POST')).toBe(true)
  })

  it('muestra el 422 de publicar con sus errores y deja de decir que el borrador es válido', async () => {
    iniciarSesion(usuario('admin'))
    api({ borrador: lay(), publicar: Response.json({ detail: { mensaje: 'El layout no es válido', errores: [problema('NIVEL_FALTANTE', { nivel_id: 55 })] } }, { status: 422 }) })
    renderApp('/almacen/revision')
    fireEvent.click(await screen.findByRole('button', { name: 'Publicar' }))
    expect(await within(screen.getByRole('region', { name: 'Borrador' })).findByRole('alert')).toHaveTextContent('El layout no es válido')
    const tarjeta = screen.getByRole('article', { name: 'Borrador del layout' })
    expect(within(tarjeta).getByRole('region', { name: 'Errores' })).toHaveTextContent('NIVEL_FALTANTE: Mensaje NIVEL_FALTANTE (nivel 55)')
    expect(within(tarjeta).queryByText('Layout válido')).not.toBeInTheDocument()
  })

  it('Generar con IA muestra el estado de carga y envía las instrucciones', async () => {
    iniciarSesion(usuario('admin'))
    let resolver: (r: Response) => void = () => {}
    const fn = api({ propuesta: () => new Promise<Response>((r) => { resolver = r }) })
    renderApp('/almacen/revision')
    fireEvent.change(await screen.findByLabelText(/Instrucciones/), { target: { value: 'Zona A junto a la entrada' } })
    fireEvent.click(screen.getByRole('button', { name: 'Generar con IA' }))
    expect(await screen.findByText('La IA está proponiendo el layout…')).toBeInTheDocument()
    const c = fn.mock.calls.find((x) => x[0].endsWith('/propuesta'))
    expect(c).toBeDefined()
    expect(JSON.parse((c![1] as RequestInit).body as string)).toEqual({ instrucciones: 'Zona A junto a la entrada' })
    resolver(Response.json(lay(), { status: 201 }))
    await waitFor(() => expect(screen.queryByText('La IA está proponiendo el layout…')).not.toBeInTheDocument())
  })

  it('muestra el 409 si ya hay un borrador', async () => {
    iniciarSesion(usuario('admin'))
    api({ propuesta: async () => Response.json({ detail: 'Ya hay un borrador de layout' }, { status: 409 }) })
    renderApp('/almacen/revision')
    fireEvent.click(await screen.findByRole('button', { name: 'Generar con IA' }))
    expect(await within(screen.getByRole('region', { name: 'Generar propuesta' })).findByRole('alert')).toHaveTextContent('Ya hay un borrador de layout')
  })

  it('Descartar pide confirmación y no borra hasta confirmar', async () => {
    iniciarSesion(usuario('admin'))
    const fn = api({ borrador: lay() })
    renderApp('/almacen/revision')
    fireEvent.click(await screen.findByRole('button', { name: 'Descartar' }))
    expect(screen.getByRole('alertdialog')).toBeInTheDocument()
    expect(fn.mock.calls.some((c) => (c[1] as RequestInit | undefined)?.method === 'DELETE')).toBe(false)
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Descartar' }))
    fireEvent.click(screen.getByRole('button', { name: 'Sí, descartar' }))
    expect(await screen.findByText('Borrador descartado')).toBeInTheDocument()
    expect(fn.mock.calls.some((c) => (c[1] as RequestInit | undefined)?.method === 'DELETE')).toBe(true)
  })

  it('lista las versiones y abre el detalle en solo lectura', async () => {
    iniciarSesion(usuario('admin'))
    api()
    renderApp('/almacen/revision')
    const lista = await screen.findByRole('region', { name: 'Versiones del layout' })
    expect(await within(lista).findAllByRole('listitem')).toHaveLength(2)
    fireEvent.click(within(lista).getByRole('button', { name: /v1 · publicado/ }))
    expect(await screen.findByRole('article', { name: /Detalle de la versión 1/ })).toBeInTheDocument()
  })
})
