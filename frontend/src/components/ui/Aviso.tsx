import { CircleAlert, CircleCheck, Info, MapPin, Route, TriangleAlert, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

type Tono = 'error' | 'exito' | 'info' | 'alerta' | 'ruta' | 'resaltado'

const TONOS: Record<Tono, { clase: string; Icono: LucideIcon }> = {
  error: { clase: 'border-red-200 bg-red-50 text-red-900', Icono: CircleAlert },
  exito: { clase: 'border-green-200 bg-green-50 text-green-900', Icono: CircleCheck },
  info: { clase: 'border-marca-200 bg-marca-50 text-marca-800', Icono: Info },
  alerta: { clase: 'border-amber-300 bg-amber-50 text-amber-950', Icono: TriangleAlert },
  // Los mismos colores que usa el visor 3D para la ruta y el resaltado.
  ruta: { clase: 'border-orange-200 bg-orange-50 text-orange-950', Icono: Route },
  resaltado: { clase: 'border-fuchsia-200 bg-fuchsia-50 text-fuchsia-950', Icono: MapPin },
}

interface Props {
  tono: Tono
  /** `alert` interrumpe al lector de pantalla; `status` espera. Sin rol, es texto fijo. */
  rol?: 'alert' | 'status'
  /** Botón o enlace a la derecha del mensaje. */
  accion?: ReactNode
  children: ReactNode
}

export function Aviso({ tono, rol, accion, children }: Props) {
  const { clase, Icono } = TONOS[tono]
  return (
    <div role={rol} className={`flex animate-entrar flex-wrap items-center gap-3 rounded-control border px-4 py-3 text-[0.9375rem] ${clase}`}>
      <Icono aria-hidden="true" className="size-5 shrink-0 self-start" />
      <div className="min-w-0 flex-1">{children}</div>
      {accion}
    </div>
  )
}
