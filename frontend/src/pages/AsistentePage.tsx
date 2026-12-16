import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError } from '../api/cliente'
import { MAX_HISTORIAL, MAX_PREGUNTA, MAX_TEXTO_HISTORIAL, useChat, type ChatOut, type MensajeHistorial } from '../api/ia'

const EJEMPLOS = [
  '¿Cuántos filtros de aceite quedan y en qué estante están?',
  '¿Qué zona está más llena?',
  '¿Qué productos debo reponer esta semana?',
] as const

// El visor 3D llega en el PR 14; mientras no exista la ruta, "Ver en 3D" queda deshabilitado.
const RUTA_3D_DISPONIBLE = false

interface Turno {
  id: number
  rol: 'usuario' | 'asistente'
  texto: string
  herramientas?: string[]
  nivelIds?: number[]
}

function mensajeError(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 503) return 'El asistente no está disponible en este momento, intenta de nuevo'
    if (e.status === 401) return 'Tu sesión expiró.'
    return e.message
  }
  return 'No se pudo contactar con el servidor.'
}

function Respuesta({ turno }: { turno: Turno }) {
  const hayNiveles = (turno.nivelIds?.length ?? 0) > 0
  return (
    <div className="max-w-3xl space-y-2 rounded-xl border border-slate-200 bg-white p-4">
      <p className="whitespace-pre-wrap">{turno.texto}</p>
      {turno.herramientas && turno.herramientas.length > 0 && (
        <p className="text-sm text-slate-500">Consulté: {turno.herramientas.join(', ')}</p>
      )}
      {hayNiveles && (
        <button
          type="button"
          disabled={!RUTA_3D_DISPONIBLE}
          title={RUTA_3D_DISPONIBLE ? undefined : 'Disponible cuando se publique el visor 3D'}
          className="min-h-12 rounded-lg border border-slate-300 px-4 font-medium disabled:cursor-not-allowed disabled:text-slate-400"
        >
          Ver en 3D
        </button>
      )}
    </div>
  )
}

export function AsistentePage() {
  const [turnos, setTurnos] = useState<Turno[]>([])
  const [texto, setTexto] = useState('')
  const [error, setError] = useState<string | null>(null)
  const chat = useChat()
  const fin = useRef<HTMLDivElement>(null)
  const siguiente = useRef(1)

  useEffect(() => {
    fin.current?.scrollIntoView?.({ block: 'end' })
  }, [turnos, chat.isPending])

  function enviar(pregunta: string) {
    const p = pregunta.trim()
    if (!p || p.length > MAX_PREGUNTA || chat.isPending) return
    const historial: MensajeHistorial[] = turnos.slice(-MAX_HISTORIAL).map((t) => ({ rol: t.rol, texto: t.texto.slice(0, MAX_TEXTO_HISTORIAL) }))
    setError(null)
    setTexto('')
    setTurnos((ts) => [...ts, { id: siguiente.current++, rol: 'usuario', texto: p }])
    chat.mutate(
      { pregunta: p, historial },
      {
        onSuccess: (r: ChatOut) =>
          setTurnos((ts) => [
            ...ts,
            {
              id: siguiente.current++,
              rol: 'asistente',
              texto: r.respuesta,
              herramientas: [...new Set(r.herramientas_usadas.map((h) => h.nombre))],
              nivelIds: r.nivel_ids,
            },
          ]),
        onError: (e) => setError(mensajeError(e)),
      },
    )
  }

  function alEnviar(ev: FormEvent) {
    ev.preventDefault()
    enviar(texto)
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h2 className="text-xl font-semibold">Asistente IA</h2>
      <div className="space-y-3" aria-live="polite">
        {turnos.length === 0 && !chat.isPending && (
          <div className="space-y-3">
            <p className="text-slate-500">Pregunta por el inventario en lenguaje natural. Prueba con una de estas:</p>
            <div className="flex flex-col gap-2">
              {EJEMPLOS.map((e) => (
                <button
                  key={e}
                  type="button"
                  onClick={() => enviar(e)}
                  className="min-h-12 rounded-lg border border-slate-300 bg-white px-4 py-2 text-left font-medium"
                >
                  {e}
                </button>
              ))}
            </div>
          </div>
        )}
        {turnos.map((t) =>
          t.rol === 'usuario' ? (
            <div key={t.id} className="ml-auto w-fit max-w-xl rounded-xl bg-slate-800 p-4 text-white">
              {t.texto}
            </div>
          ) : (
            <Respuesta key={t.id} turno={t} />
          ),
        )}
        {chat.isPending && (
          <p role="status" aria-busy="true" className="text-slate-500">
            Consultando el inventario…
          </p>
        )}
        {error && (
          <p role="alert" className="rounded-xl border border-red-300 bg-red-50 p-4 text-red-800">
            {error}
          </p>
        )}
        <div ref={fin} />
      </div>
      <form onSubmit={alEnviar} className="space-y-2">
        <label htmlFor="pregunta" className="block font-medium">
          Tu pregunta
        </label>
        <textarea
          id="pregunta"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          maxLength={MAX_PREGUNTA}
          rows={3}
          className="w-full rounded-lg border border-slate-300 p-3 text-lg"
        />
        <div className="flex items-center justify-between">
          <span className="text-sm text-slate-500">
            {texto.length}/{MAX_PREGUNTA}
          </span>
          <button
            type="submit"
            disabled={chat.isPending || texto.trim().length === 0}
            className="min-h-12 rounded-lg bg-slate-800 px-6 font-medium text-white disabled:opacity-50"
          >
            Enviar
          </button>
        </div>
      </form>
    </div>
  )
}
