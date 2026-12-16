import type { EstadoConexion } from '../../api/eventos'

const TEXTO: Record<EstadoConexion, string> = {
  conectando: 'Conectando…',
  conectado: 'En vivo',
  reconectando: 'Reconectando…',
}

/** Indicador discreto de la conexión SSE. */
export function IndicadorVivo({ estado }: { estado: EstadoConexion }) {
  const vivo = estado === 'conectado'
  return (
    <span
      role="status"
      aria-label={`Actualización: ${TEXTO[estado]}`}
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-sm ${
        vivo ? 'border-green-300 bg-green-50 text-green-800' : 'border-amber-300 bg-amber-50 text-amber-900'
      }`}
    >
      <span aria-hidden="true" className={`size-2 rounded-full ${vivo ? 'bg-green-600' : 'animate-pulse bg-amber-500'}`} />
      {TEXTO[estado]}
    </span>
  )
}
