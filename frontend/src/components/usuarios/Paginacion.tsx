import { botonSecundario } from './estilos'

export function Paginacion({ pagina, total, tamano, onCambiar, unidad = 'usuarios' }: { pagina: number; total: number; tamano: number; onCambiar: (p: number) => void; unidad?: string }) {
  const totalPaginas = Math.max(1, Math.ceil(total / tamano))
  return (
    <div className="flex items-center gap-3">
      <button type="button" className={botonSecundario} disabled={pagina <= 1} onClick={() => onCambiar(pagina - 1)}>
        Anterior
      </button>
      <span>
        Página {pagina} de {totalPaginas} ({total} {unidad})
      </span>
      <button type="button" className={botonSecundario} disabled={pagina >= totalPaginas} onClick={() => onCambiar(pagina + 1)}>
        Siguiente
      </button>
    </div>
  )
}
