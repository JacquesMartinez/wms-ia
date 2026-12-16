import { Box, SendHorizontal, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { TextoFormateado } from '../components/comun/TextoFormateado'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando } from '../components/ui/Estados'
import { botonPrimario, botonSecundario, etiqueta, panel } from '../components/ui/estilos'
import { useNavigate } from 'react-router-dom'
import { rutaVer3D } from '../almacen3d/niveles'
import { ApiError } from '../api/cliente'
import { MAX_HISTORIAL, MAX_PREGUNTA, MAX_TEXTO_HISTORIAL, useChat, type ChatOut, type MensajeHistorial } from '../api/ia'

const EJEMPLOS = [
  '¿Cuántos filtros de aceite quedan y en qué estante están?',
  '¿Qué zona está más llena?',
  '¿Qué productos debo reponer esta semana?',
] as const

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
  const navegar = useNavigate()
  const nivelIds = turno.nivelIds ?? []
  const hayNiveles = nivelIds.length > 0
  return (
    <div className="flex animate-entrar gap-3">
      <Avatar />
      <div className={`${panel} min-w-0 space-y-3 rounded-tl-md p-4 sm:p-5`}>
        <TextoFormateado texto={turno.texto} />
        {turno.herramientas && turno.herramientas.length > 0 && (
          <p className="text-sm text-tinta-tenue">Consulté: {turno.herramientas.join(', ')}</p>
        )}
        {hayNiveles && (
          <button type="button" onClick={() => navegar(rutaVer3D(nivelIds))} className={botonSecundario}>
            <Box aria-hidden="true" className="size-5" />
            Ver en 3D
          </button>
        )}
      </div>
    </div>
  )
}

function Avatar() {
  return (
    <span aria-hidden="true" className="flex size-10 shrink-0 items-center justify-center rounded-full bg-noche text-white">
      <Sparkles className="size-5" />
    </span>
  )
}

function Bienvenida({ onElegir }: { onElegir: (pregunta: string) => void }) {
  return (
    <div className="my-auto space-y-6 py-6">
      <div className="space-y-2">
        <p className="font-titulo text-2xl font-bold tracking-tight text-balance [font-stretch:108%]">¿Qué quieres saber del almacén?</p>
        <p className="text-tinta-suave">Pregunta por el inventario en lenguaje natural. Prueba con una de estas:</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        {EJEMPLOS.map((e) => (
          <button key={e} type="button" onClick={() => onElegir(e)} className={`${panel} min-h-12 p-4 text-left font-medium text-balance transition-colors hover:border-marca-300 hover:bg-marca-50`}>
            {e}
          </button>
        ))}
      </div>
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
    <div className="mx-auto flex min-h-[calc(100dvh-7rem)] max-w-4xl flex-col gap-5 lg:min-h-[calc(100dvh-4rem)]">
      <EncabezadoPagina titulo="Asistente IA" descripcion="Responde con los datos reales del inventario. Solo consulta: no mueve nada." />
      <div className="flex flex-1 flex-col gap-5" aria-live="polite">
        {turnos.length === 0 && !chat.isPending && <Bienvenida onElegir={enviar} />}
        {turnos.map((t) =>
          t.rol === 'usuario' ? (
            <div key={t.id} className="ml-auto w-fit max-w-xl animate-entrar rounded-panel rounded-br-md bg-marca-600 px-4 py-3 text-white">
              {t.texto}
            </div>
          ) : (
            <Respuesta key={t.id} turno={t} />
          ),
        )}
        {chat.isPending && <div className="flex items-center gap-3"><Avatar /><Cargando>Consultando el inventario…</Cargando></div>}
        {error && <Aviso tono="error" rol="alert">{error}</Aviso>}
        <div ref={fin} className="scroll-mb-60" />
      </div>
      <form onSubmit={alEnviar} className="sticky bottom-0 -mx-1 bg-lienzo px-1 pb-4">
        <label htmlFor="pregunta" className={etiqueta}>
          Tu pregunta
        </label>
        <div className={`${panel} mt-1.5 border-borde p-2 focus-within:border-marca-500 focus-within:ring-3 focus-within:ring-marca-100`}>
          <textarea
            id="pregunta"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            maxLength={MAX_PREGUNTA}
            rows={2}
            className="block w-full resize-none px-2.5 py-1.5 text-lg outline-none"
          />
          <div className="flex items-center justify-between pl-2.5">
            <span className="text-sm text-tinta-tenue tabular-nums">
              {texto.length}/{MAX_PREGUNTA}
            </span>
            <button type="submit" disabled={chat.isPending || texto.trim().length === 0} className={botonPrimario}>
              Enviar
              <SendHorizontal aria-hidden="true" className="size-5" />
            </button>
          </div>
        </div>
      </form>
    </div>
  )
}
