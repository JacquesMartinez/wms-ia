import { PerspectiveCamera, Vector3 } from 'three'
import { describe, expect, it } from 'vitest'
import { LAYOUT_PRUEBA } from './fixtures'
import {
  calcularVista, cajaConPuntos, cajaDeNiveles, construirEscena, enRadianes, esArrastre, girarY, huellaEstante, limitarObjetivo,
  FOV, puertaEntrada,
  rectanguloPasillo, rectanguloZona,
} from './geometria'
import { parsearNiveles, rutaVer3D } from './niveles'
import type { EstanteLayout, Layout } from './types'

describe('construirEscena (AC-43)', () => {
  const escena = construirEscena(LAYOUT_PRUEBA)

  it('crea exactamente una instancia por nivel del layout, sin agregar elementos', () => {
    expect(escena.niveles.map((n) => n.nivelId)).toEqual([6, 7, 8, 20, 21])
    expect(escena.estantes).toHaveLength(2)
    expect(escena.zonas).toHaveLength(2)
    expect(escena.pasillos).toHaveLength(2)
  })

  it('el centro del estante es (x, z): la caja del nivel va de y a y + alto', () => {
    const n8 = escena.niveles.find((n) => n.nivelId === 8)!
    expect(n8.centro).toEqual([4.25, 2.75, 9])
    expect(n8.tamano).toEqual([3.5, 1.5, 1])
    expect(n8.rotacionY).toBe(0)
    expect(n8.caja).toEqual({ min: [2.5, 2, 8.5], max: [6, 3.5, 9.5] })
  })

  it('rotación 90: rotation.y = grados * PI / 180 y la huella intercambia largo y fondo', () => {
    const n20 = escena.niveles.find((n) => n.nivelId === 20)!
    expect(n20.rotacionY).toBeCloseTo(Math.PI / 2, 10)
    expect(n20.centro).toEqual([20, 0.6, 5])
    // Medidas locales sin rotar: largo 3 sobre el eje local x, fondo 1 sobre z.
    expect(n20.tamano).toEqual([3, 1.2, 1])
    expect(n20.caja.min[0]).toBeCloseTo(19.5)
    expect(n20.caja.max[0]).toBeCloseTo(20.5)
    expect(n20.caja.min[2]).toBeCloseTo(3.5)
    expect(n20.caja.max[2]).toBeCloseTo(6.5)
  })

  it('cada estante tiene 4 postes dentro de su huella y un larguero por nivel más la tapa', () => {
    expect(escena.postes).toHaveLength(8)
    expect(escena.tablas).toHaveLength(5 + 2)
    const girado = LAYOUT_PRUEBA.estantes[1]
    const h = huellaEstante(girado)
    for (const p of escena.postes.slice(4)) {
      expect(p.centro[0]).toBeGreaterThan(h.xmin)
      expect(p.centro[0]).toBeLessThan(h.xmax)
      expect(p.centro[2]).toBeGreaterThan(h.zmin)
      expect(p.centro[2]).toBeLessThan(h.zmax)
    }
    expect(escena.alturaMaxima).toBe(3.5)
  })

  it('escala a unas 2000 ubicaciones con una instancia por nivel', () => {
    const estantes: EstanteLayout[] = Array.from({ length: 200 }, (_, i) => ({
      id: i + 1, pasillo_id: 1, x: 1 + (i % 20) * 1.8, z: 1 + Math.floor(i / 20) * 2, largo: 1.5, fondo: 1, rotacion: 0,
      niveles: Array.from({ length: 10 }, (_, k) => ({ nivel_id: i * 10 + k + 1, numero: k + 1, y: k * 0.7, alto: 0.7 })),
    }))
    const grande: Layout = { ...LAYOUT_PRUEBA, estantes }
    const g = construirEscena(grande)
    expect(g.niveles).toHaveLength(2000)
    expect(new Set(g.niveles.map((n) => n.nivelId)).size).toBe(2000)
  })
})

describe('rectángulos de planta', () => {
  it('zona: (x, z) es la esquina mínima', () => {
    expect(rectanguloZona(LAYOUT_PRUEBA.zonas[0])).toEqual({ id: 1, cx: 8.25, cz: 12.5, dx: 12.5, dz: 8 })
  })

  it('pasillo horizontal: segmento ensanchado ancho/2 por lado y sin prolongar las puntas', () => {
    expect(rectanguloPasillo(LAYOUT_PRUEBA.pasillos[0])).toEqual({ id: 1, cx: 8.25, cz: 11, dx: 12.5, dz: 3 })
  })

  it('pasillo vertical', () => {
    expect(rectanguloPasillo(LAYOUT_PRUEBA.pasillos[1])).toEqual({ id: 2, cx: 22, cz: 7, dx: 2, dz: 8 })
  })

  it('huella con 0, 90, 180 y 270', () => {
    const base = { x: 10, z: 10, largo: 4, fondo: 1 }
    expect(huellaEstante({ ...base, rotacion: 0 })).toMatchObject({ dx: 4, dz: 1, xmin: 8, xmax: 12, zmin: 9.5, zmax: 10.5 })
    expect(huellaEstante({ ...base, rotacion: 180 })).toMatchObject({ dx: 4, dz: 1 })
    expect(huellaEstante({ ...base, rotacion: 90 })).toMatchObject({ dx: 1, dz: 4, xmin: 9.5, xmax: 10.5, zmin: 8, zmax: 12 })
    expect(huellaEstante({ ...base, rotacion: 270 })).toMatchObject({ dx: 1, dz: 4 })
  })

  it('el frente de la rotación 0 mira a +z y el de 90 a +x (convención de three.js)', () => {
    const [x0, z0] = girarY(0, 1, enRadianes(0))
    expect([Math.round(x0), Math.round(z0)]).toEqual([0, 1])
    const [x90, z90] = girarY(0, 1, enRadianes(90))
    expect([Math.round(x90), Math.round(z90)]).toEqual([1, 0])
    const [x180, z180] = girarY(0, 1, enRadianes(180))
    expect([Math.round(x180), Math.round(z180)]).toEqual([0, -1])
  })
})

describe('cámara', () => {
  const { almacen } = LAYOUT_PRUEBA

  it('la vista inicial apunta al centro del almacén y lo deja dentro del alcance de zoom', () => {
    const v = calcularVista(almacen, 1.6)
    expect(v.objetivo[0]).toBe(20)
    expect(v.objetivo[2]).toBe(12.5)
    expect(v.posicion[1]).toBeGreaterThan(0)
    expect(v.distancia).toBeLessThan(v.distanciaMax)
    expect(v.distancia).toBeGreaterThan(v.distanciaMin)
  })

  it('en pantalla vertical la cámara se aleja para que quepa todo', () => {
    expect(calcularVista(almacen, 0.6).distancia).toBeGreaterThan(calcularVista(almacen, 1.8).distancia)
  })

  it('encuadra los niveles resaltados y se ignoran los ids que no existen', () => {
    const { niveles } = construirEscena(LAYOUT_PRUEBA)
    const caja = cajaDeNiveles(niveles, [6, 20, 999])!
    expect(caja.min).toEqual([2.5, 0, 3.5])
    expect(caja.max).toEqual([20.5, 1.2, 9.5])
    const foco = calcularVista(almacen, 1.6, caja)
    expect(foco.objetivo).toEqual([11.5, 0.6, 6.5])
    expect(foco.distancia).toBeLessThanOrEqual(calcularVista(almacen, 1.6).distancia)
    expect(cajaDeNiveles(niveles, [999])).toBeNull()
  })

  it('la caja de encuadre se amplía con los puntos de la ruta y no cambia sin ruta', () => {
    const { niveles } = construirEscena(LAYOUT_PRUEBA)
    const caja = cajaDeNiveles(niveles, [6])!
    expect(cajaConPuntos(caja, null)).toBe(caja)
    expect(cajaConPuntos(caja, [])).toBe(caja)
    const con = cajaConPuntos(caja, [[0, 12], [5, 12]])!
    expect(con.min).toEqual([0, 0, 8.5])
    expect(con.max).toEqual([6, 1, 12])
    expect(cajaConPuntos(null, [[1, 2], [3, 1]])).toEqual({ min: [1, 0, 1], max: [3, 0, 2] })
    expect(cajaConPuntos(null, null)).toBeNull()
  })

  it('el objetivo de la cámara no sale del almacén', () => {
    expect(limitarObjetivo([-5, -1, 50], almacen)).toEqual([0, 0, 25])
    expect(limitarObjetivo([10, 2, 10], almacen)).toEqual([10, 2, 10])
  })

  it('la entrada se dibuja sobre la pared más cercana', () => {
    expect(puertaEntrada(almacen).centro).toEqual([0, 0.03, 12])
    expect(puertaEntrada({ ...almacen, entrada: { x: 15, z: 25 } }).tamano[0]).toBe(3)
  })
})

describe('parámetro niveles', () => {
  it('lee ids enteros positivos, sin repetidos ni basura', () => {
    expect(parsearNiveles('6,20')).toEqual([6, 20])
    expect(parsearNiveles(' 6 , 6,x,-3,0,2.5,20')).toEqual([6, 20])
    expect(parsearNiveles(null)).toEqual([])
    expect(parsearNiveles('')).toEqual([])
  })

  it('arma la ruta del visor', () => {
    expect(rutaVer3D([6, 20])).toBe('/almacen/3d?niveles=6,20')
    expect(rutaVer3D([])).toBe('/almacen/3d')
  })
})

describe('clic o arrastre (AC-47, AC-50)', () => {
  it('un clic con un temblor mínimo selecciona; girar la cámara no', () => {
    expect(esArrastre(0)).toBe(false)
    expect(esArrastre(3)).toBe(false)
    expect(esArrastre(40)).toBe(true)
  })
})

describe('encuadre del almacén completo', () => {
  it('en un visor casi cuadrado la cámara se aleja para que quepa el ancho', () => {
    const { almacen } = LAYOUT_PRUEBA
    const ancho = calcularVista(almacen, 1.9, null).distancia
    const cuadrado = calcularVista(almacen, 1, null).distancia
    const vertical = calcularVista(almacen, 0.6, null).distancia
    expect(cuadrado).toBeGreaterThan(ancho)
    expect(vertical).toBeGreaterThan(cuadrado)
  })

  // Con la cámara de three.js, no con la fórmula: 603x420 y 1089x420 son tamaños reales del visor del borrador.
  it.each([[603, 420], [1089, 420], [900, 620], [420, 420], [358, 420], [2000, 420]])('en %i x %i caben las ocho esquinas', (ancho, alto) => {
    for (const almacen of [LAYOUT_PRUEBA.almacen, { ...LAYOUT_PRUEBA.almacen, largo: 80, ancho: 10 }, { ...LAYOUT_PRUEBA.almacen, largo: 10, ancho: 80 }]) {
      const v = calcularVista(almacen, ancho / alto, null)
      const camara = new PerspectiveCamera(FOV, ancho / alto, 0.1, 5000)
      camara.position.set(...v.posicion)
      camara.lookAt(...v.objetivo)
      camara.updateMatrixWorld()
      let borde = 0
      for (const x of [0, almacen.largo]) for (const y of [0, Math.min(almacen.alto, 3)]) for (const z of [0, almacen.ancho]) {
        const p = new Vector3(x, y, z).project(camara)
        borde = Math.max(borde, Math.abs(p.x), Math.abs(p.y))
      }
      expect(borde).toBeLessThan(1)
      expect(borde).toBeGreaterThan(0.9) // ni más lejos de lo necesario
    }
  })
})
