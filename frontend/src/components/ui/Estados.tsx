import { LoaderCircle, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

/** Espera con texto: siempre dice qué se está cargando. */
export function Cargando({ children }: { children: ReactNode }) {
  return (
    <p role="status" aria-busy="true" className="flex items-center gap-2.5 py-2 text-tinta-suave">
      <LoaderCircle aria-hidden="true" className="size-5 shrink-0 animate-spin text-marca-500" />
      <span>{children}</span>
    </p>
  )
}

/** Vista sin datos: un ícono y una frase que dice qué pasa o qué hacer. */
export function Vacio({ Icono, children, compacto = false }: { Icono: LucideIcon; children: ReactNode; compacto?: boolean }) {
  return (
    <div className={`flex flex-col items-center justify-center gap-3 px-6 text-center text-tinta-suave ${compacto ? 'py-8' : 'rounded-panel border border-dashed border-borde py-14'}`}>
      <span className="flex size-12 items-center justify-center rounded-full bg-marca-50 text-marca-600">
        <Icono aria-hidden="true" className="size-6" />
      </span>
      <p className="max-w-md text-balance">{children}</p>
    </div>
  )
}
