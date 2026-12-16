import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { INTERVALO_RESPALDO_MS, useEstadoAlmacen, useNivelDetalle, useSincronizarVersionLayout } from './almacen'
import { EVENTO_SESION_EXPIRADA } from './cliente'
import { SILENCIO_MAXIMO_MS, aplicarEvento, esperaReconexion, useEventosAlmacen } from './eventos'

const codificador = new TextEncoder()

/** Una conexión SSE controlada por la prueba. */
function flujo() {
  let ctl!: ReadableStreamDefaultController<Uint8Array>
  const body = new ReadableStream<Uint8Array>({ start: (c) => { ctl = c } })
  return {
    respuesta: new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } }),
    enviar: (t: string) => ctl.enqueue(codificador.encode(t)),
    cerrar: () => ctl.close(),
  }
}

const ESTADO = { generado_en: '2026-12-16T10:00:00Z', layout_version: 1, niveles: [{ nivel_id: 1, carga_kg: 1, carga_m3: 1, ocupacion_pct: 10, color: 'verde' }] }

type Intento = (signal: AbortSignal | null | undefined) => Response | Promise<Response>

/** Simula la API: cada intento de /almacen/eventos usa el siguiente manejador; el estado cuenta peticiones. */
function simularApi(intentos: Intento[]) {
  const llamadas = { eventos: 0, estado: 0 }
  const señales: (AbortSignal | null | undefined)[] = []
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith('/almacen/eventos')) {
      const i = llamadas.eventos++
      señales.push(init?.signal)
      return (intentos[Math.min(i, intentos.length - 1)])(init?.signal)
    }
    if (url.endsWith('/almacen/estado')) {
      llamadas.estado++
      return Response.json(ESTADO)
    }
    return Response.json({ detail: 'x' }, { status: 404 })
  })
  vi.stubGlobal('fetch', fn)
  return { llamadas, señales, fn }
}

const falla: Intento = () => { throw new TypeError('Failed to fetch') }
const estadoHttp = (status: number): Intento => () => new Response('x', { status })

function envoltorio() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const Envoltorio = ({ children }: { children: ReactNode }) => <QueryClientProvider client={qc}>{children}</QueryClientProvider>
  return { qc, Envoltorio }
}

/** Avanza el reloj falso y deja correr las promesas pendientes. */
const avanzar = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms) })

beforeEach(() => {
  vi.useFakeTimers()
  localStorage.setItem('wms_token', 'tok')
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  localStorage.clear()
})

function useVivo() {
  const c = useEventosAlmacen()
  const e = useEstadoAlmacen(c === 'conectado')
  return { c, e }
}

describe('SSE del almacén', () => {
  it('conecta con Authorization y pasa a conectado', async () => {
    const f = flujo()
    const { fn } = simularApi([() => f.respuesta])
    const { Envoltorio } = envoltorio()
    const { result } = renderHook(() => useEventosAlmacen(), { wrapper: Envoltorio })
    expect(result.current).toBe('conectando')
    await avanzar(0)
    expect(result.current).toBe('conectado')
    const init = fn.mock.calls[0][1] as RequestInit
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer tok')
  })

  it('un evento inventario partido entre chunks invalida almacen-estado una sola vez', async () => {
    const f = flujo()
    simularApi([() => f.respuesta])
    const { qc, Envoltorio } = envoltorio()
    const invalidar = vi.spyOn(qc, 'invalidateQueries')
    renderHook(() => useEventosAlmacen(), { wrapper: Envoltorio })
    await avanzar(0)
    f.enviar('event: inventario\ndata: {"niveles": [3, 8], "movi')
    await avanzar(0)
    expect(invalidar).not.toHaveBeenCalled()
    f.enviar('miento_id": 120}\n\n')
    await avanzar(0)
    expect(invalidar).toHaveBeenCalledWith({ queryKey: ['almacen-estado'] })
    expect(invalidar.mock.calls.filter((c) => c[0]?.queryKey?.[0] === 'almacen-estado')).toHaveLength(1)
    // También se invalida el detalle de los niveles afectados.
    expect(invalidar).toHaveBeenCalledWith({ queryKey: ['almacen-nivel', 3] })
    expect(invalidar).toHaveBeenCalledWith({ queryKey: ['almacen-nivel', 8] })
  })

  it('el evento layout recarga el layout y los comentarios no hacen nada', async () => {
    const f = flujo()
    simularApi([() => f.respuesta])
    const { qc, Envoltorio } = envoltorio()
    const invalidar = vi.spyOn(qc, 'invalidateQueries')
    renderHook(() => useEventosAlmacen(), { wrapper: Envoltorio })
    await avanzar(0)
    f.enviar(': ping\n\n')
    await avanzar(0)
    expect(invalidar).not.toHaveBeenCalled()
    f.enviar('event: layout\ndata: {"version": 4}\n\n')
    await avanzar(0)
    expect(invalidar).toHaveBeenCalledWith({ queryKey: ['layout'] })
  })

  it('ignora datos mal formados sin romper', () => {
    const qc = new QueryClient()
    const invalidar = vi.spyOn(qc, 'invalidateQueries')
    aplicarEvento(qc, { evento: 'inventario', datos: 'no es json' })
    expect(invalidar).toHaveBeenCalledTimes(1)
  })

  it('reconecta con espera creciente 1, 2, 5, 10 y 30 s (máx. 30 s)', async () => {
    const { llamadas } = simularApi([falla])
    const { Envoltorio } = envoltorio()
    const { result } = renderHook(() => useEventosAlmacen(), { wrapper: Envoltorio })
    await avanzar(0)
    expect(llamadas.eventos).toBe(1)
    expect(result.current).toBe('reconectando')
    const instantes: [number, number][] = [[999, 1], [1, 2], [2000, 3], [5000, 4], [10000, 5], [30000, 6], [30000, 7]]
    // Cada par: tiempo que se avanza y llamadas acumuladas esperadas; tras cada fallo se espera el siguiente intervalo.
    for (const [ms, total] of instantes) {
      await avanzar(ms)
      expect(llamadas.eventos).toBe(total)
    }
    expect([0, 1, 2, 3, 4, 5, 9].map(esperaReconexion)).toEqual([1000, 2000, 5000, 10000, 30000, 30000, 30000])
  })

  it('un status distinto de 200 cuenta como caída', async () => {
    const { llamadas } = simularApi([estadoHttp(500)])
    const { Envoltorio } = envoltorio()
    const { result } = renderHook(() => useEventosAlmacen(), { wrapper: Envoltorio })
    await avanzar(0)
    expect(result.current).toBe('reconectando')
    await avanzar(1000)
    expect(llamadas.eventos).toBe(2)
  })

  it('un 401 cierra la sesión y no reintenta', async () => {
    const { llamadas } = simularApi([estadoHttp(401)])
    const expirada = vi.fn()
    window.addEventListener(EVENTO_SESION_EXPIRADA, expirada)
    const { Envoltorio } = envoltorio()
    renderHook(() => useEventosAlmacen(), { wrapper: Envoltorio })
    await avanzar(60000)
    window.removeEventListener(EVENTO_SESION_EXPIRADA, expirada)
    expect(expirada).toHaveBeenCalledTimes(1)
    expect(llamadas.eventos).toBe(1)
  })

  it('un silencio de más de 70 s (sin ping) se toma como conexión muerta y reconecta', async () => {
    const f1 = flujo()
    const f2 = flujo()
    const { llamadas, señales } = simularApi([() => f1.respuesta, () => f2.respuesta])
    const { Envoltorio } = envoltorio()
    const { result } = renderHook(() => useEventosAlmacen(), { wrapper: Envoltorio })
    await avanzar(0)
    // Mientras llegan pings la conexión se mantiene.
    for (let i = 0; i < 4; i++) {
      await avanzar(25000)
      f1.enviar(': ping\n\n')
      await avanzar(0)
    }
    expect(llamadas.eventos).toBe(1)
    señales[0]?.addEventListener('abort', () => f1.cerrar())
    await avanzar(SILENCIO_MAXIMO_MS)
    expect(result.current).toBe('reconectando')
    await avanzar(1000)
    expect(llamadas.eventos).toBe(2)
  })

  it('cierra la conexión al desmontar y no reconecta', async () => {
    const f = flujo()
    const { llamadas, señales } = simularApi([() => f.respuesta])
    const { Envoltorio } = envoltorio()
    const { unmount } = renderHook(() => useEventosAlmacen(), { wrapper: Envoltorio })
    await avanzar(0)
    expect(señales[0]?.aborted).toBe(false)
    unmount()
    expect(señales[0]?.aborted).toBe(true)
    await avanzar(120000)
    expect(llamadas.eventos).toBe(1)
  })
})

describe('polling de respaldo (P-21, AC-63, AC-81)', () => {
  it('con SSE conectado no hay peticiones periódicas de estado', async () => {
    const f = flujo()
    const { llamadas } = simularApi([() => f.respuesta])
    const { Envoltorio } = envoltorio()
    const { result } = renderHook(useVivo, { wrapper: Envoltorio })
    await avanzar(0)
    expect(result.current.c).toBe('conectado')
    expect(llamadas.estado).toBe(1)
    await avanzar(60000)
    f.enviar(': ping\n\n')
    expect(llamadas.estado).toBe(1)
  })

  it('con SSE caído consulta el estado cada 3 s y al reconectar hace UNA petición y apaga el polling', async () => {
    const f = flujo()
    // Tres fallos (t = 0, 1 s y 3 s) y luego conecta (t = 8 s).
    const { llamadas } = simularApi([falla, falla, falla, () => f.respuesta])
    const { Envoltorio } = envoltorio()
    const { result } = renderHook(useVivo, { wrapper: Envoltorio })
    await avanzar(0)
    expect(llamadas.estado).toBe(1)
    await avanzar(INTERVALO_RESPALDO_MS)
    expect(llamadas.estado).toBe(2)
    await avanzar(INTERVALO_RESPALDO_MS)
    expect(llamadas.estado).toBe(3)
    expect(result.current.c).toBe('reconectando')
    // t = 6 s: el cuarto intento (t = 8 s) todavía no ocurrió.
    expect(llamadas.eventos).toBe(3)
    await avanzar(2000)
    expect(llamadas.eventos).toBe(4)
    expect(result.current.c).toBe('conectado')
    // En el mismo instante del polling puede haber una petición en vuelo; después, solo la de resincronización.
    const alReconectar = llamadas.estado
    await avanzar(0)
    expect(llamadas.estado).toBeLessThanOrEqual(alReconectar + 1)
    const tras = llamadas.estado
    await avanzar(30000)
    expect(llamadas.estado).toBe(tras)
  })

  it('al reconectar tras una caída con la conexión estable, la resincronización es una sola petición', async () => {
    const f1 = flujo()
    const f2 = flujo()
    const { llamadas } = simularApi([() => f1.respuesta, () => f2.respuesta])
    const { Envoltorio } = envoltorio()
    const { result } = renderHook(useVivo, { wrapper: Envoltorio })
    await avanzar(0)
    expect(llamadas.estado).toBe(1)
    f1.cerrar()
    await avanzar(0)
    expect(result.current.c).toBe('reconectando')
    await avanzar(1000)
    expect(result.current.c).toBe('conectado')
    expect(llamadas.estado).toBe(2)
    await avanzar(30000)
    expect(llamadas.estado).toBe(2)
  })
})

describe('detalle del panel tras un corte (AC-75, AC-81)', () => {
  const detalles = (fn: ReturnType<typeof simularApi>['fn']) => fn.mock.calls.filter((c) => c[0].includes('/ubicaciones/niveles/7')).length
  function usePanel() {
    const v = useVivo()
    useNivelDetalle(7)
    return v
  }

  it('al reconectar se vuelve a pedir el detalle abierto', async () => {
    const f1 = flujo()
    const f2 = flujo()
    const { fn } = simularApi([() => f1.respuesta, () => f2.respuesta])
    const { Envoltorio } = envoltorio()
    const { result } = renderHook(usePanel, { wrapper: Envoltorio })
    await avanzar(0)
    f1.cerrar()
    await avanzar(0)
    const antes = detalles(fn)
    await avanzar(1000)
    expect(result.current.c).toBe('conectado')
    expect(detalles(fn)).toBe(antes + 1)
    await avanzar(30000)
    expect(detalles(fn)).toBe(antes + 1)
  })

  it('con el SSE caído el detalle se refresca con cada sondeo', async () => {
    const { fn } = simularApi([falla])
    const { Envoltorio } = envoltorio()
    renderHook(usePanel, { wrapper: Envoltorio })
    await avanzar(0)
    const antes = detalles(fn)
    // El margen cubre el aviso de la respuesta al componente, que llega justo después del sondeo.
    await avanzar(INTERVALO_RESPALDO_MS + 100)
    expect(detalles(fn)).toBe(antes + 1)
    await avanzar(INTERVALO_RESPALDO_MS)
    expect(detalles(fn)).toBe(antes + 2)
  })

  it('si la primera conexión tarda, el estado ya cargado se vuelve a pedir al conectar', async () => {
    const f = flujo()
    const { llamadas } = simularApi([() => new Promise<Response>((r) => setTimeout(() => r(f.respuesta), 2000))])
    const { Envoltorio } = envoltorio()
    renderHook(useVivo, { wrapper: Envoltorio })
    await avanzar(0)
    expect(llamadas.estado).toBe(1)
    await avanzar(2000)
    expect(llamadas.estado).toBe(2)
    await avanzar(30000)
    expect(llamadas.estado).toBe(2)
  })
})

describe('layout_version', () => {
  it('si el estado trae otra versión recarga el layout publicado; con la misma no hace nada', () => {
    const { qc, Envoltorio } = envoltorio()
    const invalidar = vi.spyOn(qc, 'invalidateQueries')
    const { rerender } = renderHook(({ v }: { v: number }) => useSincronizarVersionLayout(2, v), { wrapper: Envoltorio, initialProps: { v: 2 } })
    expect(invalidar).not.toHaveBeenCalled()
    rerender({ v: 3 })
    expect(invalidar).toHaveBeenCalledWith({ queryKey: ['layout', 'publicado'] })
  })

  it('sin versión vigente (null) no hace nada', () => {
    const { qc, Envoltorio } = envoltorio()
    const invalidar = vi.spyOn(qc, 'invalidateQueries')
    renderHook(() => useSincronizarVersionLayout(2, null), { wrapper: Envoltorio })
    expect(invalidar).not.toHaveBeenCalled()
  })
})
