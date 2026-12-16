// Geometría pura del almacén 3D: convierte el layout publicado en cajas listas para instanciar.
// Sin three.js ni DOM, para poder probarla en jsdom (AC-43). Convención de specs/almacen-3d.md §3.1:
//  - estante: (x, z) es el CENTRO de la huella; rotación en grados sobre y; rotation.y = grados * PI / 180.
//  - nivel: y = base sobre el piso, alto = su altura; caja = huella del estante x [y, y + alto].
//  - zona: (x, z) es la ESQUINA mínima.
//  - pasillo: segmento central (x1, z1) -> (x2, z2) ensanchado ancho/2 a cada lado, sin prolongar las puntas.
import type { AlmacenLayout, EstanteLayout, Layout, PasilloLayout, ZonaLayout } from './types'

export type Vec3 = readonly [number, number, number]

/** Grosor visual de los largueros y lado de los postes del estante (m). */
export const GROSOR_TABLA = 0.05
export const LADO_POSTE = 0.07
/** La caja de carga de un nivel se dibuja algo más chica que el nivel para que se vea la estructura. */
export const MARGEN_CAJA_Y = 0.1
export const MARGEN_CAJA_XZ = 0.1

export interface CajaMundo {
  min: Vec3
  max: Vec3
}

export interface InstanciaNivel {
  nivelId: number
  estanteId: number
  numero: number
  /** Centro de la caja exacta del nivel (huella del estante x [y, y + alto]). */
  centro: Vec3
  /** Medidas locales (largo, alto, fondo) antes de rotar. */
  tamano: Vec3
  /** Rotación sobre el eje y en radianes. */
  rotacionY: number
  /** Caja alineada a los ejes que ocupa en el mundo (para encuadrar la cámara). */
  caja: CajaMundo
}

export interface InstanciaEstructura {
  centro: Vec3
  tamano: Vec3
  rotacionY: number
}

export interface RectanguloPlano {
  id: number
  /** Centro y medidas en planta (x, z). */
  cx: number
  cz: number
  dx: number
  dz: number
}

export interface InstanciaEstante {
  id: number
  pasilloId: number
  centro: Vec3
  /** Altura total del estante (máx. y + alto de sus niveles). */
  altura: number
}

export interface EscenaGeometria {
  niveles: InstanciaNivel[]
  /** Postes y largueros (estructura visible del estante). */
  postes: InstanciaEstructura[]
  tablas: InstanciaEstructura[]
  zonas: (RectanguloPlano & { codigo: string })[]
  pasillos: (RectanguloPlano & { zonaId: number })[]
  estantes: InstanciaEstante[]
  alturaMaxima: number
}

export const enRadianes = (grados: number): number => (grados * Math.PI) / 180

/** Huella (AABB) en planta: con 0/180 dx = largo, dz = fondo; con 90/270 se intercambian. */
export function huellaEstante(e: Pick<EstanteLayout, 'x' | 'z' | 'largo' | 'fondo' | 'rotacion'>) {
  const girado = e.rotacion === 90 || e.rotacion === 270
  const dx = girado ? e.fondo : e.largo
  const dz = girado ? e.largo : e.fondo
  return { dx, dz, xmin: e.x - dx / 2, xmax: e.x + dx / 2, zmin: e.z - dz / 2, zmax: e.z + dz / 2 }
}

/** Rotación sobre y de un vector local (lx, lz) con la convención de three.js (rotation.y positivo). */
export function girarY(lx: number, lz: number, rad: number): [number, number] {
  const c = Math.cos(rad)
  const s = Math.sin(rad)
  return [lx * c + lz * s, -lx * s + lz * c]
}

export function rectanguloZona(z: ZonaLayout): RectanguloPlano {
  return { id: z.id, cx: z.x + z.largo / 2, cz: z.z + z.ancho / 2, dx: z.largo, dz: z.ancho }
}

export function rectanguloPasillo(p: PasilloLayout): RectanguloPlano {
  const horizontal = p.z1 === p.z2
  const largoSegmento = horizontal ? Math.abs(p.x2 - p.x1) : Math.abs(p.z2 - p.z1)
  const cx = (p.x1 + p.x2) / 2
  const cz = (p.z1 + p.z2) / 2
  return horizontal
    ? { id: p.id, cx, cz, dx: largoSegmento, dz: p.ancho }
    : { id: p.id, cx, cz, dx: p.ancho, dz: largoSegmento }
}

function cajaDeNivel(e: EstanteLayout, y: number, alto: number): CajaMundo {
  const h = huellaEstante(e)
  return { min: [h.xmin, y, h.zmin], max: [h.xmax, y + alto, h.zmax] }
}

function alturaEstante(e: EstanteLayout): number {
  return e.niveles.reduce((m, n) => Math.max(m, n.y + n.alto), 0)
}

function estructuraDeEstante(e: EstanteLayout, rad: number, postes: InstanciaEstructura[], tablas: InstanciaEstructura[]) {
  const altura = alturaEstante(e)
  if (altura <= 0) return
  const ox = e.largo / 2 - LADO_POSTE / 2
  const oz = e.fondo / 2 - LADO_POSTE / 2
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const [dx, dz] = girarY(sx * ox, sz * oz, rad)
      postes.push({ centro: [e.x + dx, altura / 2, e.z + dz], tamano: [LADO_POSTE, altura, LADO_POSTE], rotacionY: rad })
    }
  }
  for (const n of e.niveles) {
    tablas.push({ centro: [e.x, n.y + GROSOR_TABLA / 2, e.z], tamano: [e.largo, GROSOR_TABLA, e.fondo], rotacionY: rad })
  }
  tablas.push({ centro: [e.x, altura - GROSOR_TABLA / 2, e.z], tamano: [e.largo, GROSOR_TABLA, e.fondo], rotacionY: rad })
}

/** Una instancia por nivel del layout y nada más: el cliente no agrega elementos propios (AC-43). */
export function construirEscena(layout: Layout): EscenaGeometria {
  const niveles: InstanciaNivel[] = []
  const postes: InstanciaEstructura[] = []
  const tablas: InstanciaEstructura[] = []
  const estantes: InstanciaEstante[] = []
  let alturaMaxima = 0
  for (const e of layout.estantes) {
    const rad = enRadianes(e.rotacion)
    const altura = alturaEstante(e)
    alturaMaxima = Math.max(alturaMaxima, altura)
    estantes.push({ id: e.id, pasilloId: e.pasillo_id, centro: [e.x, altura / 2, e.z], altura })
    for (const n of e.niveles) {
      niveles.push({
        nivelId: n.nivel_id,
        estanteId: e.id,
        numero: n.numero,
        centro: [e.x, n.y + n.alto / 2, e.z],
        tamano: [e.largo, n.alto, e.fondo],
        rotacionY: rad,
        caja: cajaDeNivel(e, n.y, n.alto),
      })
    }
    estructuraDeEstante(e, rad, postes, tablas)
  }
  return {
    niveles,
    postes,
    tablas,
    estantes,
    alturaMaxima,
    zonas: layout.zonas.map((z) => ({ ...rectanguloZona(z), codigo: z.codigo })),
    pasillos: layout.pasillos.map((p) => ({ ...rectanguloPasillo(p), zonaId: p.zona_id })),
  }
}

/** Medidas y centro de la caja de carga (la caja del nivel menos los márgenes de la estructura). */
export function cajaDeCarga(n: InstanciaNivel): { centro: Vec3; tamano: Vec3 } {
  const [l, a, f] = n.tamano
  const alto = Math.max(a * 0.5, a - MARGEN_CAJA_Y)
  return {
    centro: [n.centro[0], n.centro[1] - a / 2 + GROSOR_TABLA + alto / 2, n.centro[2]],
    tamano: [Math.max(l - MARGEN_CAJA_XZ, l * 0.5), alto, Math.max(f - MARGEN_CAJA_XZ, f * 0.5)],
  }
}

// --- Cámara ---

export interface VistaCamara {
  objetivo: Vec3
  posicion: Vec3
  distancia: number
  distanciaMin: number
  distanciaMax: number
}

export const FOV = 45
/** Dirección desde el objetivo hacia la cámara: vista en diagonal desde el lado de la entrada. */
const DIRECCION: Vec3 = (() => {
  const v: Vec3 = [-0.25, 1.0, 0.45]
  const n = Math.hypot(...v)
  return [v[0] / n, v[1] / n, v[2] / n]
})()

function distanciaParaRadio(radio: number, aspecto: number): number {
  const vertical = (FOV * Math.PI) / 180 / 2
  const horizontal = Math.atan(Math.tan(vertical) * Math.max(aspecto, 0.3))
  return radio / Math.sin(Math.min(vertical, horizontal))
}

/** Aire alrededor del almacén: 1 = las esquinas tocan el borde del visor. */
const AIRE = 1.06
/** Alto que se garantiza a la vista en todo el contorno (m): muros y estantes habituales. */
const ALTO_VISIBLE = 3

/** Distancia mínima a la que las ocho esquinas del almacén caben en el visor, con la perspectiva real. */
function distanciaGlobal(almacen: AlmacenLayout, objetivo: Vec3, aspecto: number): number {
  const tanV = Math.tan((FOV * Math.PI) / 180 / 2) / AIRE
  const tanH = tanV * Math.max(aspecto, 0.3)
  const [dx, dy, dz] = DIRECCION
  // Ejes de la pantalla: derecha = vertical x dirección; arriba = dirección x derecha.
  const h = Math.hypot(dx, dz)
  const [rx, rz] = [dz / h, -dx / h]
  const [ux, uy, uz] = [dy * rz, dz * rx - dx * rz, -dy * rx]
  let distancia = 0
  for (const x of [0, almacen.largo]) {
    for (const y of [0, Math.min(almacen.alto, ALTO_VISIBLE)]) {
      for (const z of [0, almacen.ancho]) {
        const [px, py, pz] = [x - objetivo[0], y - objetivo[1], z - objetivo[2]]
        // Lo que la esquina se acerca a la cámara: las cercanas se ven más grandes.
        const cerca = px * dx + py * dy + pz * dz
        const aLoAncho = Math.abs(px * rx + pz * rz)
        const aLoAlto = Math.abs(px * ux + py * uy + pz * uz)
        distancia = Math.max(distancia, cerca + aLoAncho / tanH, cerca + aLoAlto / tanV)
      }
    }
  }
  return distancia
}

function vistaDesde(objetivo: Vec3, distancia: number): Omit<VistaCamara, 'distanciaMin' | 'distanciaMax'> {
  return {
    objetivo,
    distancia,
    posicion: [objetivo[0] + DIRECCION[0] * distancia, objetivo[1] + DIRECCION[1] * distancia, objetivo[2] + DIRECCION[2] * distancia],
  }
}

/** Vista que encuadra todo el almacén, o la caja `foco` (niveles resaltados) si se indica. */
export function calcularVista(almacen: AlmacenLayout, aspecto: number, foco?: CajaMundo | null): VistaCamara {
  const grande = Math.max(almacen.largo, almacen.ancho)
  const centro: Vec3 = [almacen.largo / 2, Math.min(almacen.alto, ALTO_VISIBLE) * 0.3, almacen.ancho / 2]
  const global = vistaDesde(centro, distanciaGlobal(almacen, centro, aspecto))
  const limites = { distanciaMin: 1.5, distanciaMax: Math.max(global.distancia * 1.6, grande * 2) }
  if (!foco) return { ...global, ...limites }
  const objetivo: Vec3 = [(foco.min[0] + foco.max[0]) / 2, (foco.min[1] + foco.max[1]) / 2, (foco.min[2] + foco.max[2]) / 2]
  const radio = Math.max(4, 0.5 * Math.hypot(foco.max[0] - foco.min[0], foco.max[1] - foco.min[1], foco.max[2] - foco.min[2]) + 3)
  const distancia = Math.min(distanciaParaRadio(radio, aspecto), global.distancia)
  return { ...vistaDesde(objetivo, distancia), ...limites }
}

/** Caja que contiene a los niveles pedidos (los ids que no estén en el layout se ignoran). */
export function cajaDeNiveles(niveles: InstanciaNivel[], ids: readonly number[]): CajaMundo | null {
  const pedidos = new Set(ids)
  let caja: CajaMundo | null = null
  for (const n of niveles) {
    if (!pedidos.has(n.nivelId)) continue
    caja = caja
      ? {
          min: [Math.min(caja.min[0], n.caja.min[0]), Math.min(caja.min[1], n.caja.min[1]), Math.min(caja.min[2], n.caja.min[2])],
          max: [Math.max(caja.max[0], n.caja.max[0]), Math.max(caja.max[1], n.caja.max[1]), Math.max(caja.max[2], n.caja.max[2])],
        }
      : n.caja
  }
  return caja
}

/** Amplía `caja` (o crea una) para que contenga los puntos (x, z) de una ruta sobre el piso. */
export function cajaConPuntos(caja: CajaMundo | null, puntos: readonly (readonly [number, number])[] | null | undefined): CajaMundo | null {
  if (!puntos || puntos.length === 0) return caja
  let min: Vec3 = caja ? caja.min : [puntos[0][0], 0, puntos[0][1]]
  let max: Vec3 = caja ? caja.max : [puntos[0][0], 0, puntos[0][1]]
  for (const [x, z] of puntos) {
    min = [Math.min(min[0], x), Math.min(min[1], 0), Math.min(min[2], z)]
    max = [Math.max(max[0], x), max[1], Math.max(max[2], z)]
  }
  return { min, max }
}

/** Mantiene el objetivo de la cámara dentro del almacén (AC-50). */
export function limitarObjetivo(p: Vec3, almacen: AlmacenLayout): Vec3 {
  const c = (v: number, max: number) => Math.min(Math.max(v, 0), max)
  return [c(p[0], almacen.largo), c(p[1], almacen.alto), c(p[2], almacen.ancho)]
}

/** Pared más cercana a la entrada y el sentido en que se extiende la puerta. */
export function puertaEntrada(almacen: AlmacenLayout): { centro: Vec3; tamano: Vec3 } {
  const { entrada, largo, ancho } = almacen
  const dist = [
    { lado: 'x0', d: Math.abs(entrada.x) },
    { lado: 'xL', d: Math.abs(entrada.x - largo) },
    { lado: 'z0', d: Math.abs(entrada.z) },
    { lado: 'zA', d: Math.abs(entrada.z - ancho) },
  ].sort((a, b) => a.d - b.d)[0]
  const sobreX = dist.lado === 'x0' || dist.lado === 'xL'
  // Puerta de 3 m (o menos si la pared es corta) a lo largo de la pared, 0,8 m hacia adentro.
  return sobreX
    ? { centro: [entrada.x, 0.03, entrada.z], tamano: [0.8, 0.06, Math.min(3, ancho)] }
    : { centro: [entrada.x, 0.03, entrada.z], tamano: [Math.min(3, largo), 0.06, 0.8] }
}

/** Píxeles que puede moverse el puntero entre pulsar y soltar para que siga siendo un clic. */
export const TOLERANCIA_CLIC_PX = 4

/** Girar la cámara también termina en un `click`: si el puntero se movió, no es una selección. */
export function esArrastre(delta: number): boolean {
  return delta > TOLERANCIA_CLIC_PX
}
