import { ChevronLeft, ChevronRight } from 'lucide-react'
import { botonSecundario } from '../ui/estilos'

export function Paginacion({ pagina, total, tamano, onCambiar, unidad = 'usuarios' }: { pagina: number; total: number; tamano: number; onCambiar: (p: number) => void; unidad?: string }) {
  const totalPaginas = Math.max(1, Math.ceil(total / tamano))
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-tinta-suave tabular-nums">
        Página {pagina} de {totalPaginas} ({total} {unidad})
      </p>
      <div className="flex gap-2">
        <button type="button" className={botonSecundario} disabled={pagina <= 1} onClick={() => onCambiar(pagina - 1)}>
          <ChevronLeft aria-hidden="true" className="-ml-1 size-5" />
          Anterior
        </button>
        <button type="button" className={botonSecundario} disabled={pagina >= totalPaginas} onClick={() => onCambiar(pagina + 1)}>
          Siguiente
          <ChevronRight aria-hidden="true" className="-mr-1 size-5" />
        </button>
      </div>
    </div>
  )
}
