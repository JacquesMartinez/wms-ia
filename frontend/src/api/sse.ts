// Parser de Server-Sent Events para `fetch` con streaming (no hay EventSource: necesitamos la cabecera Authorization).

export interface EventoSse {
  /** Nombre del evento (`message` si no trae `event:`). */
  evento: string
  datos: string
}

export interface ParserSse {
  /** Alimenta un trozo de texto; los eventos pueden llegar partidos entre trozos. */
  alimentar(trozo: string): void
}

/**
 * Parser incremental según el formato SSE: líneas `campo: valor`, evento terminado por línea vacía,
 * `: comentario` ignorado (el `: ping` del servidor), `data:` repetido se une con salto de línea.
 * Acepta \n, \r\n y \r como fin de línea.
 */
export function crearParserSse(alRecibir: (e: EventoSse) => void, alLatido?: () => void): ParserSse {
  let resto = ''
  let evento = ''
  let datos: string[] = []
  let ultimoFueCR = false

  function linea(texto: string) {
    if (texto === '') {
      if (datos.length > 0) alRecibir({ evento: evento || 'message', datos: datos.join('\n') })
      evento = ''
      datos = []
      return
    }
    if (texto.startsWith(':')) {
      alLatido?.()
      return
    }
    const i = texto.indexOf(':')
    const campo = i === -1 ? texto : texto.slice(0, i)
    let valor = i === -1 ? '' : texto.slice(i + 1)
    if (valor.startsWith(' ')) valor = valor.slice(1)
    if (campo === 'event') evento = valor
    else if (campo === 'data') datos.push(valor)
  }

  return {
    alimentar(trozo: string) {
      let texto = resto + trozo
      // Un \n justo después de un \r del trozo anterior pertenece al mismo fin de línea.
      if (ultimoFueCR && texto.startsWith('\n')) texto = texto.slice(1)
      ultimoFueCR = false
      let inicio = 0
      for (let i = 0; i < texto.length; i++) {
        const c = texto[i]
        if (c !== '\n' && c !== '\r') continue
        if (c === '\r' && i === texto.length - 1) {
          // \r al final: puede venir un \n en el siguiente trozo.
          linea(texto.slice(inicio, i))
          inicio = i + 1
          ultimoFueCR = true
          break
        }
        linea(texto.slice(inicio, i))
        if (c === '\r' && texto[i + 1] === '\n') i++
        inicio = i + 1
      }
      resto = texto.slice(inicio)
    },
  }
}
