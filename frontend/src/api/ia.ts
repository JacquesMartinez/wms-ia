import { useMutation } from '@tanstack/react-query'
import { apiFetch } from './cliente'
import { useInvalidarStock, type Movimiento } from './movimientos'

export interface MensajeHistorial {
  rol: 'usuario' | 'asistente'
  texto: string
}

export interface HerramientaUsada {
  nombre: string
  argumentos: Record<string, unknown>
}

export interface ChatIn {
  pregunta: string
  historial?: MensajeHistorial[]
}

export interface ChatOut {
  respuesta: string
  herramientas_usadas: HerramientaUsada[]
  consulta_id: number
  nivel_ids: number[]
}

export const MAX_PREGUNTA = 1000
export const MAX_HISTORIAL = 10
// backend/app/schemas/ia.py acepta max 2000 caracteres por turno del historial; margen de seguridad.
export const MAX_TEXTO_HISTORIAL = 1900

export function useChat() {
  return useMutation({
    mutationFn: (datos: ChatIn) => apiFetch<ChatOut>('/ia/chat', { method: 'POST', body: JSON.stringify(datos) }),
  })
}

// --- Sugerencia de ubicación (RN-07: la IA propone; el movimiento solo se crea al confirmar) ---
/** El backend da hasta 3 propuestas; la UI nunca muestra más (ni en tarjetas ni en el visor). */
export const MAX_SUGERIDAS = 3

export interface Propuesta {
  nivel_id: number
  ruta: string
  orden: number
  justificacion: string
  ocupacion_resultante_pct: number
}

export interface Sugerencia {
  id: number
  producto: { id: number; sku: string; nombre: string }
  cantidad: number
  origen_nivel_id: number | null
  estado: 'pendiente' | 'confirmada' | 'ignorada'
  consulta_id: number | null
  fuente: 'llm' | 'determinista'
  propuestas: Propuesta[]
  nivel_confirmado_id: number | null
  mensaje: string | null
}

export interface SugerenciaIn {
  producto_id: number
  cantidad: number
  origen_nivel_id?: number
}

export function useSugerirUbicacion() {
  return useMutation({
    mutationFn: (datos: SugerenciaIn) =>
      apiFetch<Sugerencia>('/ia/sugerir-ubicacion', { method: 'POST', body: JSON.stringify(datos) }),
  })
}

export function useIgnorarSugerencia() {
  return useMutation({
    mutationFn: (id: number) => apiFetch<Sugerencia>(`/ia/sugerencias/${id}/ignorar`, { method: 'POST' }),
  })
}

export function useConfirmarSugerencia() {
  const invalidar = useInvalidarStock()
  return useMutation({
    mutationFn: ({ id, nivel_id }: { id: number; nivel_id: number }) =>
      apiFetch<Movimiento>(`/ia/sugerencias/${id}/confirmar`, { method: 'POST', body: JSON.stringify({ nivel_id }) }),
    onSuccess: () => invalidar(),
  })
}
