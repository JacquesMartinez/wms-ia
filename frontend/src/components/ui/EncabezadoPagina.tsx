import type { ReactNode } from 'react'

interface Props {
  titulo: string
  descripcion?: ReactNode
  /** Junto al título: indicadores de estado. */
  junto?: ReactNode
  /** A la derecha: acción principal de la pantalla. */
  acciones?: ReactNode
}

export function EncabezadoPagina({ titulo, descripcion, junto, acciones }: Props) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0 space-y-1">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-titulo text-2xl font-bold tracking-tight [font-stretch:112%] sm:text-[1.75rem] sm:leading-9">{titulo}</h2>
          {junto}
        </div>
        {descripcion && <p className="text-tinta-suave">{descripcion}</p>}
      </div>
      {acciones}
    </header>
  )
}
