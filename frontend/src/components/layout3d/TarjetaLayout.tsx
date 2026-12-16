import { CircleAlert, CircleCheck } from 'lucide-react'
import type { LayoutOut, ProblemaLayout } from '../../api/layout'
import { panel, tituloPanel } from '../ui/estilos'
import { ETIQUETA_ORIGEN, fecha } from './utils'

function ubicar(p: ProblemaLayout): string {
  const partes: string[] = []
  if (p.nivel_id !== null) partes.push(`nivel ${p.nivel_id}`)
  if (p.estante_id !== null) partes.push(`estante ${p.estante_id}`)
  if (p.pasillo_id !== null) partes.push(`pasillo ${p.pasillo_id}`)
  if (p.zona_id !== null) partes.push(`zona ${p.zona_id}`)
  return partes.join(' · ')
}

export function ListaProblemas({ titulo, problemas, tipo }: { titulo: string; problemas: ProblemaLayout[]; tipo: 'error' | 'advertencia' }) {
  if (problemas.length === 0) return null
  const estilo = tipo === 'error' ? 'border-red-200 bg-red-50 text-red-900' : 'border-amber-300 bg-amber-50 text-amber-950'
  return (
    <section aria-label={titulo} className={`space-y-1 rounded-control border p-4 ${estilo}`}>
      <h4 className="font-semibold">
        {titulo} ({problemas.length})
      </h4>
      <ul className="space-y-1 text-sm">
        {problemas.map((p, i) => (
          <li key={`${p.codigo}-${i}`}>
            <code className="font-semibold">{p.codigo}</code>: {p.mensaje}
            {ubicar(p) && <span className="opacity-80"> ({ubicar(p)})</span>}
          </li>
        ))}
      </ul>
    </section>
  )
}

/** `plana`: sin marco propio, para cuando ya está dentro de un panel. */
export function TarjetaLayout({ titulo, l, plana = false }: { titulo: string; l: LayoutOut; plana?: boolean }) {
  return (
    <article aria-label={titulo} className={`space-y-4 ${plana ? '' : `${panel} p-5 sm:p-6`}`}>
      <h3 className={tituloPanel}>{titulo}</h3>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-[0.9375rem] [&_dt]:text-sm [&_dt]:text-tinta-tenue">
        <div><dt>Versión</dt><dd>v{l.version}</dd></div>
        <div><dt>Origen</dt><dd>{ETIQUETA_ORIGEN[l.origen]}</dd></div>
        <div><dt>Creado</dt><dd>{fecha(l.creado_en)}</dd></div>
        <div><dt>Publicado</dt><dd>{fecha(l.publicado_en)}</dd></div>
      </dl>
      <p className="flex items-center gap-2 text-[0.9375rem] font-medium">
        {l.valido ? <CircleCheck aria-hidden="true" className="size-5 text-green-600" /> : <CircleAlert aria-hidden="true" className="size-5 text-red-600" />}
        {l.valido ? 'Layout válido' : 'Layout con errores: no se puede publicar'}
      </p>
      <ListaProblemas titulo="Errores" problemas={l.errores} tipo="error" />
      <ListaProblemas titulo="Advertencias" problemas={l.advertencias} tipo="advertencia" />
    </article>
  )
}
