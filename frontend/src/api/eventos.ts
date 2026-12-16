// Actualización en vivo del 3D: SSE por `fetch` con streaming (GET /almacen/eventos) y reconexión.
import { useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { CLAVE_ESTADO, CLAVE_NIVEL } from './almacen'
import { BASE_URL, CLAVE_TOKEN, EVENTO_SESION_EXPIRADA } from './cliente'
import { CLAVE_DASHBOARD } from './dashboard'
import { CLAVE_LAYOUT } from './layout'
import { crearParserSse, type EventoSse } from './sse'

/** Espera entre reintentos: 1 s, 2 s, 5 s, 10 s y 30 s como máximo. */
export const ESPERAS_RECONEXION_MS = [1000, 2000, 5000, 10000, 30000] as const
/** El servidor manda `: ping` cada 25 s; sin ningún byte en este tiempo la conexión se da por muerta. */
export const SILENCIO_MAXIMO_MS = 70_000

/** Al conectar por primera vez, un estado cargado hace más de esto pudo perderse algún evento. */
const ESTADO_VIEJO_MS = 1000

export type EstadoConexion = 'conectando' | 'conectado' | 'reconectando'

export function esperaReconexion(intento: number): number {
  return ESPERAS_RECONEXION_MS[Math.min(intento, ESPERAS_RECONEXION_MS.length - 1)]
}

function numeros(valor: unknown): number[] {
  return Array.isArray(valor) ? valor.filter((n): n is number => typeof n === 'number') : []
}

/** Aplica un evento del servidor a las queries; los datos mal formados se ignoran. */
export function aplicarEvento(qc: QueryClient, e: EventoSse): void {
  let datos: unknown = null
  try {
    datos = JSON.parse(e.datos)
  } catch {
    // Evento sin JSON válido: se trata como evento sin datos.
  }
  if (e.evento === 'inventario') {
    void qc.invalidateQueries({ queryKey: CLAVE_ESTADO })
    // Si el nivel abierto en el panel cambió, su detalle también se vuelve a pedir.
    const niveles = datos && typeof datos === 'object' && 'niveles' in datos ? numeros(datos.niveles) : []
    for (const id of niveles) void qc.invalidateQueries({ queryKey: [...CLAVE_NIVEL, id] })
  } else if (e.evento === 'layout') {
    void qc.invalidateQueries({ queryKey: CLAVE_LAYOUT })
  } else if (e.evento === 'alerta_stock') {
    void qc.invalidateQueries({ queryKey: CLAVE_DASHBOARD })
  }
}

/**
 * Mantiene abierta la conexión SSE mientras el componente esté montado.
 * Devuelve el estado de la conexión; `conectado` es lo que apaga el polling de respaldo.
 */
export function useEventosAlmacen(): EstadoConexion {
  const qc = useQueryClient()
  const [estado, setEstado] = useState<EstadoConexion>('conectando')

  useEffect(() => {
    const control = new AbortController()
    let temporizador: ReturnType<typeof setTimeout> | undefined
    let vigilante: ReturnType<typeof setTimeout> | undefined
    let intento = 0
    let huboCaida = false
    let conexion: AbortController | null = null

    function programarVigilante() {
      clearTimeout(vigilante)
      vigilante = setTimeout(() => conexion?.abort(), SILENCIO_MAXIMO_MS)
    }

    async function leer(cuerpo: ReadableStream<Uint8Array>) {
      const lector = cuerpo.getReader()
      const decodificador = new TextDecoder()
      const parser = crearParserSse((e) => aplicarEvento(qc, e), programarVigilante)
      for (;;) {
        const { done, value } = await lector.read()
        if (done) return
        programarVigilante()
        parser.alimentar(decodificador.decode(value, { stream: true }))
      }
    }

    async function conectar() {
      conexion = new AbortController()
      const alAbortar = () => conexion?.abort()
      control.signal.addEventListener('abort', alAbortar)
      try {
        const token = localStorage.getItem(CLAVE_TOKEN)
        const headers: Record<string, string> = { Accept: 'text/event-stream' }
        if (token) headers.Authorization = `Bearer ${token}`
        const r = await fetch(`${BASE_URL}/almacen/eventos`, { headers, signal: conexion.signal })
        if (r.status === 401) {
          window.dispatchEvent(new Event(EVENTO_SESION_EXPIRADA))
          return
        }
        if (!r.ok || !r.body) throw new Error(`SSE ${r.status}`)
        intento = 0
        setEstado('conectado')
        // Al reconectar se resincroniza con UNA sola petición de estado (AC-63, AC-75), más el detalle
        // abierto en el panel. Igual si la primera conexión tardó y el estado cargado ya es viejo.
        const cargado = qc.getQueryState(CLAVE_ESTADO)?.dataUpdatedAt ?? 0
        if (huboCaida || (cargado > 0 && Date.now() - cargado > ESTADO_VIEJO_MS)) {
          void qc.invalidateQueries({ queryKey: CLAVE_ESTADO })
          void qc.invalidateQueries({ queryKey: CLAVE_NIVEL })
        }
        huboCaida = false
        programarVigilante()
        await leer(r.body)
      } catch {
        // Corte o error de red: se reintenta abajo, salvo que nos hayan desmontado.
      } finally {
        control.signal.removeEventListener('abort', alAbortar)
        clearTimeout(vigilante)
      }
      if (control.signal.aborted) return
      huboCaida = true
      setEstado('reconectando')
      temporizador = setTimeout(() => void conectar(), esperaReconexion(intento++))
    }

    void conectar()
    return () => {
      control.abort()
      clearTimeout(temporizador)
      clearTimeout(vigilante)
    }
  }, [qc])

  return estado
}
