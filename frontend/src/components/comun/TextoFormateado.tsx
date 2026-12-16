import type { ReactNode } from 'react'

/**
 * Formato mínimo para las respuestas de la IA: **negrita**, listas, títulos y tablas de Markdown.
 * Todo lo demás (HTML, enlaces, imágenes) sale como texto: la respuesta nunca inserta HTML ni carga nada externo.
 */
export function TextoFormateado({ texto }: { texto: string }) {
  return <div className="space-y-2.5 leading-relaxed">{bloques(texto).map((b, i) => <Bloque key={i} b={b} />)}</div>
}

type TipoBloque = 'tabla' | 'lista' | 'titulo' | 'parrafo'
interface DatosBloque {
  tipo: TipoBloque
  lineas: string[]
}

const ES_VINETA = /^\s*(?:[-*•]|\d+[.)])\s+/
const ES_TITULO = /^\s*#{1,6}\s+/
const ES_SEPARADOR = /^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$/

function tipoDe(linea: string): TipoBloque {
  if (/^\s*\|.*\|\s*$/.test(linea)) return 'tabla'
  if (ES_TITULO.test(linea)) return 'titulo'
  return ES_VINETA.test(linea) ? 'lista' : 'parrafo'
}

/** Agrupa líneas seguidas del mismo tipo; una línea en blanco separa bloques. */
function bloques(texto: string): DatosBloque[] {
  const salida: DatosBloque[] = []
  let seguido = false
  for (const linea of texto.split(/\r?\n/)) {
    if (linea.trim() === '') {
      seguido = false
      continue
    }
    const tipo = tipoDe(linea)
    const ultimo = salida.at(-1)
    if (seguido && ultimo?.tipo === tipo && tipo !== 'titulo') ultimo.lineas.push(linea)
    else salida.push({ tipo, lineas: [linea] })
    seguido = true
  }
  return salida
}

function negritas(texto: string): ReactNode[] {
  return texto.split(/\*\*(.+?)\*\*/g).map((t, i) => (i % 2 === 1 ? <strong key={i}>{t}</strong> : t))
}

const celdas = (linea: string): string[] => linea.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim())

function Bloque({ b }: { b: DatosBloque }) {
  if (b.tipo === 'titulo') return <p className="font-semibold">{negritas(b.lineas[0].replace(ES_TITULO, ''))}</p>
  if (b.tipo === 'lista') {
    return (
      <ul className="list-disc space-y-1 pl-5 marker:text-marca-500">
        {b.lineas.map((l, i) => <li key={i}>{negritas(l.replace(ES_VINETA, ''))}</li>)}
      </ul>
    )
  }
  // Una tabla necesita encabezado y separador; si no, se muestra tal cual.
  if (b.tipo === 'tabla' && b.lineas.length > 2 && ES_SEPARADOR.test(b.lineas[1])) {
    return (
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-tinta-tenue">
            <tr>{celdas(b.lineas[0]).map((c, i) => <th key={i} scope="col" className="py-1.5 pr-4 font-medium">{negritas(c)}</th>)}</tr>
          </thead>
          <tbody>
            {b.lineas.slice(2).map((l, i) => (
              <tr key={i} className="border-t border-linea">
                {celdas(l).map((c, j) => <td key={j} className="py-1.5 pr-4">{negritas(c)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )
  }
  return <p className="whitespace-pre-wrap">{negritas(b.lineas.join('\n'))}</p>
}
