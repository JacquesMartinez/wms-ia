import { COLOR_OCUPACION, COLOR_RESALTADO, COLOR_RUTA, COLOR_SIN_DATO, COLOR_SUGERENCIA } from '../../almacen3d/colores'

const ITEMS = [
  { color: COLOR_OCUPACION.verde, texto: 'Menos de 70 %' },
  { color: COLOR_OCUPACION.amarillo, texto: '70 – 90 %' },
  { color: COLOR_OCUPACION.rojo, texto: 'Más de 90 %' },
  { color: COLOR_SIN_DATO, texto: 'Sin dato' },
] as const

/** Leyenda de colores de ocupación (RN-11); el contorno fucsia solo aparece si hay niveles resaltados. */
export function Leyenda({ conResaltados, conSugeridos = false, conRuta = false }: { conResaltados: boolean; conSugeridos?: boolean; conRuta?: boolean }) {
  return (
    <ul aria-label="Leyenda de ocupación" className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm text-tinta-suave">
      <li className="font-medium text-tinta">Ocupación:</li>
      {ITEMS.map((i) => (
        <li key={i.texto} className="flex items-center gap-2">
          <span aria-hidden="true" className="size-3.5 rounded-sm" style={{ backgroundColor: i.color }} />
          {i.texto}
        </li>
      ))}
      {conResaltados && (
        <li className="flex items-center gap-2">
          <span aria-hidden="true" className="size-3.5 rounded-sm border-2" style={{ borderColor: COLOR_RESALTADO, backgroundColor: `${COLOR_RESALTADO}55` }} />
          Resaltado
        </li>
      )}
      {conSugeridos && (
        <li className="flex items-center gap-2">
          <span aria-hidden="true" className="size-3.5 rounded-sm border-2" style={{ borderColor: COLOR_SUGERENCIA, backgroundColor: `${COLOR_SUGERENCIA}55` }} />
          Sugerido por la IA (1, 2, 3)
        </li>
      )}
      {conRuta && (
        <li className="flex items-center gap-2">
          <span aria-hidden="true" className="h-1.5 w-5 rounded border border-slate-900" style={{ backgroundColor: COLOR_RUTA }} />
          Ruta
        </li>
      )}
    </ul>
  )
}
