import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ChatOut } from '../api/ia'
import type { Rol } from '../api/tipos'
import { iniciarSesion, mockFetch, renderApp, usuario } from '../test/utils'

function salida(extra: Partial<ChatOut> = {}): ChatOut {
  return {
    respuesta: 'Quedan 120 filtros en Estante 3.',
    herramientas_usadas: [
      { nombre: 'buscar_producto', argumentos: {} },
      { nombre: 'stock_por_ubicacion', argumentos: {} },
      { nombre: 'buscar_producto', argumentos: { q: 'x' } },
    ],
    consulta_id: 1,
    nivel_ids: [6, 20],
    ...extra,
  }
}

const responder = (r: Response | ChatOut) =>
  mockFetch((url) => (url.includes('/ia/chat') ? (r instanceof Response ? r : Response.json(r)) : undefined))

const llamadasChat = (fn: ReturnType<typeof mockFetch>) => fn.mock.calls.filter((c) => c[0].includes('/ia/chat'))

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

async function preguntar(texto: string) {
  fireEvent.change(await screen.findByLabelText('Tu pregunta'), { target: { value: texto } })
  fireEvent.click(screen.getByRole('button', { name: 'Enviar' }))
}

describe('AsistentePage', () => {
  it('muestra la respuesta y "Consulté" sin repetir herramientas', async () => {
    iniciarSesion(usuario('operario'))
    responder(salida())
    renderApp('/asistente')
    await preguntar('filtros')
    expect(await screen.findByText('Quedan 120 filtros en Estante 3.')).toBeInTheDocument()
    expect(screen.getByText('Consulté: buscar_producto, stock_por_ubicacion')).toBeInTheDocument()
  })

  it('un ejemplo envía la pregunta con historial vacío', async () => {
    iniciarSesion(usuario('consulta'))
    const fn = responder(salida())
    renderApp('/asistente')
    fireEvent.click(await screen.findByRole('button', { name: '¿Qué zona está más llena?' }))
    await screen.findByText('Quedan 120 filtros en Estante 3.')
    const init = llamadasChat(fn)[0][1] as RequestInit
    expect(JSON.parse(init.body as string)).toEqual({ pregunta: '¿Qué zona está más llena?', historial: [] })
  })

  it('envía como máximo los últimos 10 mensajes del historial', async () => {
    iniciarSesion(usuario('admin'))
    const fn = responder(salida())
    renderApp('/asistente')
    for (let i = 0; i < 7; i++) {
      await preguntar(`p${i}`)
      await waitFor(() => expect(screen.getAllByText('Quedan 120 filtros en Estante 3.')).toHaveLength(i + 1))
    }
    const init = llamadasChat(fn)[6][1] as RequestInit
    const cuerpo = JSON.parse(init.body as string) as { historial: unknown[] }
    expect(cuerpo.historial).toHaveLength(10)
  })

  it('recorta los textos del historial a 2000 caracteres o menos', async () => {
    iniciarSesion(usuario('operario'))
    const fn = responder(salida({ respuesta: 'x'.repeat(2500) }))
    renderApp('/asistente')
    await preguntar('a')
    await screen.findByText('x'.repeat(2500))
    await preguntar('b')
    await waitFor(() => expect(llamadasChat(fn)).toHaveLength(2))
    const cuerpo = JSON.parse((llamadasChat(fn)[1][1] as RequestInit).body as string) as { historial: { texto: string }[] }
    expect(cuerpo.historial).toHaveLength(2)
    expect(cuerpo.historial.every((m) => m.texto.length <= 2000)).toBe(true)
  })

  it('muestra el estado de carga mientras espera', async () => {
    iniciarSesion(usuario('operario'))
    mockFetch((url) => (url.includes('/ia/chat') ? new Promise<Response>(() => {}) : undefined))
    renderApp('/asistente')
    await preguntar('a')
    expect(await screen.findByRole('status')).toHaveTextContent('Consultando el inventario…')
  })

  it('Ver en 3D aparece con nivel_ids y no sin ellos', async () => {
    iniciarSesion(usuario('operario'))
    responder(salida())
    renderApp('/asistente')
    await preguntar('a')
    expect(await screen.findByRole('button', { name: 'Ver en 3D' })).toHaveAttribute('title', 'Disponible cuando se publique el visor 3D')
  })

  it('sin nivel_ids no hay botón Ver en 3D', async () => {
    iniciarSesion(usuario('operario'))
    responder(salida({ nivel_ids: [] }))
    renderApp('/asistente')
    await preguntar('a')
    await screen.findByText('Quedan 120 filtros en Estante 3.')
    expect(screen.queryByRole('button', { name: 'Ver en 3D' })).not.toBeInTheDocument()
  })

  it('muestra el mensaje de 503', async () => {
    iniciarSesion(usuario('operario'))
    responder(Response.json({ detail: 'x' }, { status: 503 }))
    renderApp('/asistente')
    await preguntar('a')
    expect(await screen.findByRole('alert')).toHaveTextContent('El asistente no está disponible en este momento, intenta de nuevo')
  })

  it('muestra el mensaje del backend en 429', async () => {
    iniciarSesion(usuario('operario'))
    responder(Response.json({ detail: 'Demasiadas consultas; espere un momento' }, { status: 429 }))
    renderApp('/asistente')
    await preguntar('a')
    expect(await screen.findByRole('alert')).toHaveTextContent('Demasiadas consultas; espere un momento')
  })

  it('muestra el estado vacío con los ejemplos', async () => {
    iniciarSesion(usuario('operario'))
    renderApp('/asistente')
    expect(await screen.findByText(/lenguaje natural/)).toBeInTheDocument()
    expect(screen.getAllByRole('button').filter((b) => b.textContent?.startsWith('¿'))).toHaveLength(3)
  })

  it.each<Rol>(['admin', 'supervisor', 'operario', 'consulta'])('%s ve la entrada de menú', async (rol) => {
    iniciarSesion(usuario(rol))
    renderApp('/asistente')
    expect(await screen.findByRole('link', { name: 'Asistente IA' })).toBeInTheDocument()
  })
})
