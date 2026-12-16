import { useMutation } from '@tanstack/react-query'
import { apiFetch } from './cliente'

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
