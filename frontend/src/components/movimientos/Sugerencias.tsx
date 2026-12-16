import { MAX_SUGERIDAS, type Propuesta, type Sugerencia } from '../../api/ia'

interface Props {
  sugerencia: Sugerencia
  ocupado: boolean
  /** Nivel destacado en el visor (por la tarjeta señalada o por un clic en el 3D). */
  enfocado?: number | null
  /** Pasar el puntero o enfocar una tarjeta (nivelId) o salir de ella (null). */
  onEnfocar?: (nivelId: number | null) => void
  onConfirmar: (nivelId: number) => void
  onIgnorar: () => void
}

const FUENTE: Record<Sugerencia['fuente'], string> = {
  llm: 'Sugerencia de la IA',
  determinista: 'Respaldo automático (la IA no estuvo disponible)',
}

interface PropsTarjeta {
  p: Propuesta
  /** Número 1, 2 o 3: el mismo que lleva el nivel en el visor 3D. */
  numero: number
  ocupado: boolean
  enfocada: boolean
  onConfirmar: () => void
  onEnfocar?: (nivelId: number | null) => void
}

function Tarjeta({ p, numero, ocupado, enfocada, onConfirmar, onEnfocar }: PropsTarjeta) {
  return (
    <li
      data-nivel-id={p.nivel_id}
      data-enfocada={enfocada ? 'true' : undefined}
      onMouseEnter={() => onEnfocar?.(p.nivel_id)}
      onMouseLeave={() => onEnfocar?.(null)}
      onFocus={() => onEnfocar?.(p.nivel_id)}
      onBlur={() => onEnfocar?.(null)}
      className={`space-y-2 rounded-xl border bg-white p-4 ${enfocada ? 'border-cyan-600 ring-2 ring-cyan-600' : 'border-slate-300'}`}
    >
      <p className="flex items-start gap-3 font-semibold">
        <span aria-label={`Ubicación ${numero}`} className="flex size-8 shrink-0 items-center justify-center rounded-full bg-cyan-600 text-lg font-bold text-white">
          {numero}
        </span>
        <span>{p.ruta}</span>
      </p>
      <p>{p.justificacion}</p>
      <p className="text-sm text-slate-600">
        Ocupación resultante: {p.ocupacion_resultante_pct.toLocaleString('es', { maximumFractionDigits: 1 })} %
      </p>
      <button
        type="button"
        disabled={ocupado}
        onClick={onConfirmar}
        aria-label={`Confirmar ${p.ruta}`}
        className="min-h-12 rounded-lg bg-slate-800 px-6 font-medium text-white disabled:opacity-50"
      >
        Confirmar
      </button>
    </li>
  )
}

// El número de cada tarjeta es el que lleva su nivel en el visor 3D; data-nivel-id enlaza ambos.
export function Sugerencias({ sugerencia, ocupado, enfocado = null, onEnfocar, onConfirmar, onIgnorar }: Props) {
  return (
    <section aria-label="Sugerencias de ubicación" data-sugerencia-id={sugerencia.id} className="space-y-3">
      <p>
        <span className="rounded-full bg-slate-200 px-3 py-1 text-sm font-medium">{FUENTE[sugerencia.fuente]}</span>
      </p>
      {sugerencia.propuestas.length === 0 ? (
        <p className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-amber-900">
          {sugerencia.mensaje ?? 'No hay ubicaciones disponibles para esta cantidad.'}
        </p>
      ) : (
        <ul className="space-y-3">
          {sugerencia.propuestas.slice(0, MAX_SUGERIDAS).map((p, i) => (
            <Tarjeta
              key={p.nivel_id}
              p={p}
              numero={i + 1}
              ocupado={ocupado}
              enfocada={enfocado === p.nivel_id}
              onConfirmar={() => onConfirmar(p.nivel_id)}
              onEnfocar={onEnfocar}
            />
          ))}
        </ul>
      )}
      <button
        type="button"
        disabled={ocupado}
        onClick={onIgnorar}
        className="min-h-12 rounded-lg border border-slate-300 px-6 font-medium disabled:opacity-50"
      >
        Ignorar
      </button>
    </section>
  )
}
