import type { TipoMovimiento } from '../../api/dashboard'
import { COMO_PALABRA, ICONO_TIPO } from './tiposMovimiento'

// Sin verde, amarillo ni rojo: esos colores significan ocupación (RN-11).
const TONO: Record<TipoMovimiento, string> = {
  ENTRADA: 'bg-marca-50 text-marca-700',
  SALIDA: 'bg-violet-50 text-violet-800',
  TRASLADO: 'bg-slate-100 text-slate-700',
  AJUSTE: 'bg-white text-tinta-suave ring-1 ring-borde ring-inset',
}

export function InsigniaTipo({ tipo }: { tipo: TipoMovimiento }) {
  const Icono = ICONO_TIPO[tipo]
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full py-1 pr-3 pl-2 text-sm font-medium ${TONO[tipo]}`}>
      <Icono aria-hidden="true" className="size-4" />
      <span className={COMO_PALABRA}>{tipo}</span>
    </span>
  )
}

interface Lugar {
  ruta: string
}

/** De dónde sale y a dónde llega: una línea por extremo. */
export function Recorrido({ origen, destino }: { origen: Lugar | null; destino: Lugar | null }) {
  if (!origen && !destino) return <span>—</span>
  return (
    <div className="grid min-w-44 grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
      {origen && (
        <>
          <span className="text-tinta-tenue">Desde</span>
          <span>{origen.ruta}</span>
        </>
      )}
      {destino && (
        <>
          <span className="text-tinta-tenue">Hacia</span>
          <span>{destino.ruta}</span>
        </>
      )}
    </div>
  )
}
