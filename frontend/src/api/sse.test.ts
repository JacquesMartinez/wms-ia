import { describe, expect, it } from 'vitest'
import { crearParserSse, type EventoSse } from './sse'

function recolectar() {
  const eventos: EventoSse[] = []
  let latidos = 0
  const parser = crearParserSse((e) => eventos.push(e), () => latidos++)
  return { eventos, parser, latidos: () => latidos }
}

const TEXTO =
  ': conectado\n\nevent: inventario\ndata: {"niveles": [3, 8], "movimiento_id": 120}\n\n: ping\n\nevent: layout\ndata: {"version": 4}\n\n'

describe('parser SSE', () => {
  it('lee eventos completos y cuenta los comentarios como latido', () => {
    const { eventos, parser, latidos } = recolectar()
    parser.alimentar(TEXTO)
    expect(eventos).toEqual([
      { evento: 'inventario', datos: '{"niveles": [3, 8], "movimiento_id": 120}' },
      { evento: 'layout', datos: '{"version": 4}' },
    ])
    expect(latidos()).toBe(2)
  })

  it('tolera eventos partidos en cualquier punto, incluso carácter por carácter', () => {
    for (let corte = 1; corte < TEXTO.length; corte++) {
      const { eventos, parser } = recolectar()
      parser.alimentar(TEXTO.slice(0, corte))
      parser.alimentar(TEXTO.slice(corte))
      expect(eventos.map((e) => e.evento)).toEqual(['inventario', 'layout'])
    }
    const { eventos, parser } = recolectar()
    for (const c of TEXTO) parser.alimentar(c)
    expect(eventos).toHaveLength(2)
  })

  it('no entrega un evento hasta la línea vacía', () => {
    const { eventos, parser } = recolectar()
    parser.alimentar('event: inventario\ndata: {"niveles": [1]}\n')
    expect(eventos).toHaveLength(0)
    parser.alimentar('\n')
    expect(eventos).toHaveLength(1)
  })

  it('acepta \\r\\n (también partido entre trozos) y une varias líneas data', () => {
    const { eventos, parser } = recolectar()
    parser.alimentar('event: x\r\ndata: uno\r')
    parser.alimentar('\ndata: dos\r\n\r\n')
    expect(eventos).toEqual([{ evento: 'x', datos: 'uno\ndos' }])
  })

  it('sin `event:` el nombre es message y un bloque sin data se ignora', () => {
    const { eventos, parser } = recolectar()
    parser.alimentar('data: hola\n\nevent: vacio\n\nid: 7\n\n')
    expect(eventos).toEqual([{ evento: 'message', datos: 'hola' }])
  })
})
