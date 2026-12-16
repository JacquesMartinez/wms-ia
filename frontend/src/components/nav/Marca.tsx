/** Logotipo: una estantería con postes, vigas naranjas y cajas. */
export function Marca({ conTexto = true }: { conTexto?: boolean }) {
  return (
    <span className="flex items-center gap-3">
      <svg viewBox="0 0 24 24" aria-hidden="true" className="size-9 shrink-0">
        <path className="fill-marca-300" d="M5 6h6v4H5zM13 4h5v6h-5zM6 14h8v4H6z" />
        <path className="fill-viga" d="M3 10h18v2H3zM3 18h18v2H3z" />
        <path className="fill-white" d="M2 2h2v20H2zM20 2h2v20h-2z" />
      </svg>
      <span className={`font-titulo text-lg font-extrabold tracking-tight whitespace-nowrap text-white [font-stretch:118%] ${conTexto ? '' : 'lg:sr-only'}`}>WMS IA</span>
    </span>
  )
}
