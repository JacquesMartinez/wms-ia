import type { Propuesta, Sugerencia } from '../../api/ia'

interface Props {
  sugerencia: Sugerencia
  ocupado: boolean
  onConfirmar: (nivelId: number) => void
  onIgnorar: () => void
}

const FUENTE: Record<Sugerencia['fuente'], string> = {
  llm: 'Sugerencia de la IA',
  determinista: 'Respaldo automático (la IA no estuvo disponible)',
}

function Tarjeta({ p, ocupado, onConfirmar }: { p: Propuesta; ocupado: boolean; onConfirmar: () => void }) {
  return (
    <li data-nivel-id={p.nivel_id} className="space-y-2 rounded-xl border border-slate-300 bg-white p-4">
      <p className="font-semibold">{p.ruta}</p>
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

// El id de la sugerencia y los nivel_id (data-nivel-id) quedan listos para resaltarlos en el visor 3D (PR 14).
export function Sugerencias({ sugerencia, ocupado, onConfirmar, onIgnorar }: Props) {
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
          {sugerencia.propuestas.slice(0, 3).map((p) => (
            <Tarjeta key={p.nivel_id} p={p} ocupado={ocupado} onConfirmar={() => onConfirmar(p.nivel_id)} />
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
