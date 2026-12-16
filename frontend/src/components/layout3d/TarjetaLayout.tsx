import type { LayoutOut, ProblemaLayout } from '../../api/layout'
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
  const estilo = tipo === 'error' ? 'border-red-300 bg-red-50 text-red-800' : 'border-amber-300 bg-amber-50 text-amber-900'
  return (
    <section aria-label={titulo} className={`space-y-1 rounded-lg border p-3 ${estilo}`}>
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

export function TarjetaLayout({ titulo, l }: { titulo: string; l: LayoutOut }) {
  return (
    <article aria-label={titulo} className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
      <h3 className="font-semibold">{titulo}</h3>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-4">
        <div><dt className="text-slate-500">Versión</dt><dd>v{l.version}</dd></div>
        <div><dt className="text-slate-500">Origen</dt><dd>{ETIQUETA_ORIGEN[l.origen]}</dd></div>
        <div><dt className="text-slate-500">Creado</dt><dd>{fecha(l.creado_en)}</dd></div>
        <div><dt className="text-slate-500">Publicado</dt><dd>{fecha(l.publicado_en)}</dd></div>
      </dl>
      <p className="text-sm">
        {l.valido ? 'Layout válido' : 'Layout con errores: no se puede publicar'}
      </p>
      <ListaProblemas titulo="Errores" problemas={l.errores} tipo="error" />
      <ListaProblemas titulo="Advertencias" problemas={l.advertencias} tipo="advertencia" />
    </article>
  )
}
