import { Edges, Html, Line } from '@react-three/drei'
import { useFrame, type ThreeEvent } from '@react-three/fiber'
import { memo, useLayoutEffect, useMemo, useRef, type RefObject } from 'react'
import { BufferAttribute, Color, Object3D, Vector3, type Group, type InstancedMesh, type Material, type Mesh } from 'three'
import {
  COLOR_ENTRADA, COLOR_OCUPACION, COLOR_PASILLO, COLOR_PISO, COLOR_POSTE, COLOR_RESALTADO, COLOR_RUTA, COLOR_RUTA_BORDE,
  COLOR_SELECCION, COLOR_SIN_DATO, COLOR_SUGERENCIA, COLOR_TABLA, COLORES_ZONA,
} from './colores'
import {
  cajaDeCarga, esArrastre, puertaEntrada, type EscenaGeometria, type InstanciaEstructura, type InstanciaNivel, type Vec3,
} from './geometria'
import type { EstadoAlmacen, Etiquetas, Layout, NivelSugerido, PuntoRuta } from './types'

const ayudante = new Object3D()

function ponerMatriz(malla: InstancedMesh, i: number, centro: Vec3, tamano: Vec3, rotacionY: number) {
  ayudante.position.set(...centro)
  ayudante.rotation.set(0, rotacionY, 0)
  ayudante.scale.set(...tamano)
  ayudante.updateMatrix()
  malla.setMatrixAt(i, ayudante.matrix)
}

function terminarMatrices(malla: InstancedMesh) {
  malla.instanceMatrix.needsUpdate = true
  malla.computeBoundingSphere()
  malla.computeBoundingBox()
}

/** Cajas de estructura (postes, largueros) en una sola llamada de dibujo. */
function Estructura({ items, color }: { items: InstanciaEstructura[]; color: string }) {
  const ref = useRef<InstancedMesh>(null)
  useLayoutEffect(() => {
    const m = ref.current
    if (!m) return
    items.forEach((it, i) => ponerMatriz(m, i, it.centro, it.tamano, it.rotacionY))
    terminarMatrices(m)
  }, [items])
  if (items.length === 0) return null
  return (
    <instancedMesh key={items.length} ref={ref} args={[undefined, undefined, items.length]}>
      <boxGeometry args={[1, 1, 1]} />
      <meshStandardMaterial color={color} roughness={0.55} metalness={0.15} />
    </instancedMesh>
  )
}

interface PropsNiveles {
  niveles: InstanciaNivel[]
  estado?: EstadoAlmacen | null
  onSeleccionar?: (nivelId: number) => void
  onHover: (nivel: InstanciaNivel | null) => void
}

/**
 * Una caja por nivel. La geometría solo depende del layout; la ocupación se aplica como color de
 * instancia en un efecto aparte, así un cambio de estado nunca reconstruye la malla.
 */
function Niveles({ niveles, estado, onSeleccionar, onHover }: PropsNiveles) {
  const ref = useRef<InstancedMesh>(null)
  const cargas = useMemo(() => niveles.map(cajaDeCarga), [niveles])

  useLayoutEffect(() => {
    const m = ref.current
    if (!m) return
    cargas.forEach((c, i) => ponerMatriz(m, i, c.centro, c.tamano, niveles[i].rotacionY))
    terminarMatrices(m)
  }, [cargas, niveles])

  useLayoutEffect(() => {
    const m = ref.current
    if (!m) return
    const porNivel = new Map(estado?.niveles.map((n) => [n.nivel_id, n.color]))
    const color = new Color()
    niveles.forEach((n, i) => {
      const c = porNivel.get(n.nivelId)
      m.setColorAt(i, color.set(c ? COLOR_OCUPACION[c] : COLOR_SIN_DATO))
    })
    if (m.instanceColor) m.instanceColor.needsUpdate = true
  }, [niveles, estado])

  if (niveles.length === 0) return null
  const idDe = (e: ThreeEvent<PointerEvent | MouseEvent>) => (e.instanceId === undefined ? undefined : niveles[e.instanceId])
  return (
    <instancedMesh
      key={niveles.length}
      ref={ref}
      args={[undefined, undefined, niveles.length]}
      onClick={(e) => {
        if (esArrastre(e.delta)) return
        const n = idDe(e)
        if (!n) return
        e.stopPropagation()
        onSeleccionar?.(n.nivelId)
      }}
      onPointerMove={(e) => {
        e.stopPropagation()
        document.body.style.cursor = 'pointer'
        onHover(idDe(e) ?? null)
      }}
      onPointerOut={() => {
        document.body.style.cursor = ''
        onHover(null)
      }}
    >
      <boxGeometry args={[1, 1, 1]} />
      <meshStandardMaterial color="#ffffff" roughness={0.6} metalness={0} />
    </instancedMesh>
  )
}

interface PropsHalo {
  nivel: InstanciaNivel
  color: string
  pulsa: boolean
  /** Enfocado: más grande, más opaco y con borde grueso (tarjeta señalada o nivel sugerido pulsado). */
  fuerte?: boolean
}

/** Caja translúcida alrededor de un nivel (resaltado de búsqueda, sugerencia o selección). */
function Halo({ nivel, color, pulsa, fuerte = false }: PropsHalo) {
  const ref = useRef<Mesh>(null)
  const { centro, tamano } = cajaDeCarga(nivel)
  const margen = fuerte ? 0.3 : 0.14
  const grande: Vec3 = [tamano[0] + margen, tamano[1] + margen, tamano[2] + margen]
  useFrame(({ clock }) => {
    const mat = ref.current?.material as (Material & { opacity: number }) | undefined
    if (!mat) return
    // Enfocado: relleno casi transparente (el color de ocupación debe verse) y contorno grueso.
    const base = fuerte ? 0.06 : 0.2
    const onda = 0.5 + 0.5 * Math.sin(clock.elapsedTime * 4)
    mat.opacity = pulsa ? base + (fuerte ? 0.14 : 0.22) * onda : base
  })
  return (
    // Sin prueba de profundidad: un nivel marcado se ve aunque otro nivel del estante lo tape.
    <mesh ref={ref} position={centro as [number, number, number]} rotation={[0, nivel.rotacionY, 0]} scale={grande} renderOrder={5}>
      <boxGeometry args={[1, 1, 1]} />
      <meshBasicMaterial color={color} transparent opacity={0.4} depthWrite={false} depthTest={false} />
      <Edges color={color} lineWidth={fuerte ? 4 : 2.5} depthTest={false} renderOrder={6} />
    </mesh>
  )
}

/** Número de la sugerencia (1, 2, 3) sobre su nivel, igual al de la tarjeta. Sin oclusión: siempre se lee. */
function Insignia({ nivel, orden, fuerte }: { nivel: InstanciaNivel; orden: number; fuerte: boolean }) {
  return (
    <Html position={[nivel.centro[0], nivel.caja.max[1] + 0.55, nivel.centro[2]]} center zIndexRange={[30, 10]} style={{ pointerEvents: 'none' }}>
      <span
        data-insignia={orden}
        className={`flex items-center justify-center rounded-full border-2 border-white font-bold text-white shadow-md select-none ${
          fuerte ? 'size-11 text-2xl ring-4 ring-slate-900' : 'size-9 text-xl'
        }`}
        style={{ backgroundColor: COLOR_SUGERENCIA }}
      >
        {orden}
      </span>
    </Html>
  )
}

/** Altura de la ruta sobre el piso: por encima de zonas y pasillos para que no se funda con ellos. */
const Y_RUTA = 0.12

/** Ruta sobre el piso, solo con los puntos de la API; marca de inicio y de fin. */
function RutaPiso({ puntos }: { puntos: readonly PuntoRuta[] }) {
  const vectores = useMemo(() => puntos.map(([x, z]) => new Vector3(x, Y_RUTA, z)), [puntos])
  if (vectores.length === 0) return null
  const inicio = vectores[0]
  const fin = vectores[vectores.length - 1]
  return (
    <group renderOrder={10}>
      {vectores.length > 1 && (
        <>
          <Line points={vectores} color={COLOR_RUTA_BORDE} lineWidth={10} renderOrder={10} />
          <Line points={vectores} color={COLOR_RUTA} lineWidth={5.5} renderOrder={11} />
        </>
      )}
      <mesh position={[inicio.x, 0.2, inicio.z]}>
        <sphereGeometry args={[0.4, 24, 16]} />
        <meshBasicMaterial color={COLOR_RUTA_BORDE} />
      </mesh>
      <mesh position={[inicio.x, 0.2, inicio.z]}>
        <sphereGeometry args={[0.28, 24, 16]} />
        <meshBasicMaterial color="#ffffff" />
      </mesh>
      <mesh position={[fin.x, 1.0, fin.z]} rotation={[Math.PI, 0, 0]}>
        <coneGeometry args={[0.45, 1.1, 24]} />
        <meshBasicMaterial color={COLOR_RUTA} />
      </mesh>
      <Html position={[inicio.x, 0.9, inicio.z]} center zIndexRange={[25, 5]} style={{ pointerEvents: 'none' }}>
        <span className="whitespace-nowrap rounded-md bg-slate-900 px-2 py-0.5 text-sm font-semibold text-white shadow select-none">Inicio</span>
      </Html>
      {vectores.length > 1 && (
        <Html position={[fin.x, 2.0, fin.z]} center zIndexRange={[25, 5]} style={{ pointerEvents: 'none' }}>
          <span className="whitespace-nowrap rounded-md px-2 py-0.5 text-sm font-semibold text-white shadow select-none" style={{ backgroundColor: COLOR_RUTA }}>
            Destino
          </span>
        </Html>
      )}
    </group>
  )
}

interface PropsEtiqueta {
  posicion: Vec3
  texto: string
  grande?: boolean
  /** Objetos que tapan la etiqueta (estantes): así un rótulo del piso no flota sobre ellos. */
  oclusores?: RefObject<Group | null>[]
}

function Etiqueta({ posicion, texto, grande = false, oclusores }: PropsEtiqueta) {
  return (
    <Html
      position={posicion as [number, number, number]}
      center
      zIndexRange={[20, 0]}
      occlude={oclusores as RefObject<Object3D>[] | undefined}
      style={{ pointerEvents: 'none' }}
    >
      <span
        className={`whitespace-nowrap rounded-md border border-slate-300 bg-white/90 font-semibold text-slate-800 shadow-sm select-none ${
          grande ? 'px-3 py-1 text-base' : 'px-2 py-0.5 text-xs'
        }`}
      >
        {texto}
      </span>
    </Html>
  )
}

function Cuadricula({ largo, ancho }: { largo: number; ancho: number }) {
  const posiciones = useMemo(() => {
    const p: number[] = []
    for (let x = 5; x < largo; x += 5) p.push(x, 0.002, 0, x, 0.002, ancho)
    for (let z = 5; z < ancho; z += 5) p.push(0, 0.002, z, largo, 0.002, z)
    return new BufferAttribute(new Float32Array(p), 3)
  }, [largo, ancho])
  return (
    <lineSegments>
      <bufferGeometry>
        <primitive object={posiciones} attach="attributes-position" />
      </bufferGeometry>
      <lineBasicMaterial color="#d3dbe5" />
    </lineSegments>
  )
}

interface PropsEscena {
  layout: Layout
  geo: EscenaGeometria
  estado?: EstadoAlmacen | null
  resaltados: readonly number[]
  sugeridos: readonly NivelSugerido[]
  enfocado: number | null
  ruta: readonly PuntoRuta[] | null
  seleccionado: number | null
  etiquetas?: Etiquetas
  onSeleccionar?: (nivelId: number) => void
  onHover: (nivel: InstanciaNivel | null) => void
}

function EscenaBase({ layout, geo, estado, resaltados, sugeridos, enfocado, ruta, seleccionado, etiquetas, onSeleccionar, onHover }: PropsEscena) {
  const { largo, ancho, alto } = layout.almacen
  const puerta = useMemo(() => puertaEntrada(layout.almacen), [layout.almacen])
  const porId = useMemo(() => new Map(geo.niveles.map((n) => [n.nivelId, n])), [geo.niveles])
  const marcados = resaltados.map((id) => porId.get(id)).filter((n): n is InstanciaNivel => n !== undefined)
  const elegido = seleccionado === null ? undefined : porId.get(seleccionado)
  const marcadosIA = sugeridos
    .map((s) => ({ nivel: porId.get(s.nivelId), orden: s.orden }))
    .filter((s): s is { nivel: InstanciaNivel; orden: number } => s.nivel !== undefined)
  const grupoEstantes = useRef<Group>(null)
  const oclusores = useMemo(() => [grupoEstantes], [])
  // Con la oclusión cada rótulo lanza un rayo por cuadro: solo se rotulan los pasillos si son pocos.
  const rotulosPasillo = geo.pasillos.length <= 24
  const muros = useMemo(() => {
    const g = 0.18
    const h = 0.45
    return [
      { centro: [largo / 2, h / 2, -g / 2], tamano: [largo + 2 * g, h, g] },
      { centro: [largo / 2, h / 2, ancho + g / 2], tamano: [largo + 2 * g, h, g] },
      { centro: [-g / 2, h / 2, ancho / 2], tamano: [g, h, ancho] },
      { centro: [largo + g / 2, h / 2, ancho / 2], tamano: [g, h, ancho] },
    ] as { centro: [number, number, number]; tamano: [number, number, number] }[]
  }, [largo, ancho])

  return (
    <>
      <color attach="background" args={['#eef2f7']} />
      <ambientLight intensity={0.7} />
      <hemisphereLight args={['#ffffff', '#b8c4d6', 0.6]} />
      <directionalLight position={[largo * 0.4, alto * 5, ancho * 1.2]} intensity={1.6} />
      <directionalLight position={[-largo * 0.5, alto * 3, -ancho * 0.4]} intensity={0.5} />

      {/* Piso largo x ancho y volumen del almacén */}
      <mesh position={[largo / 2, -0.06, ancho / 2]}>
        <boxGeometry args={[largo, 0.12, ancho]} />
        <meshStandardMaterial color={COLOR_PISO} roughness={0.95} />
      </mesh>
      <Cuadricula largo={largo} ancho={ancho} />
      {/* Muros bajos en el perímetro: delimitan el almacén sin tapar la vista. */}
      {muros.map((m, i) => (
        <mesh key={i} position={m.centro}>
          <boxGeometry args={m.tamano} />
          <meshStandardMaterial color="#94a3b8" roughness={0.9} />
        </mesh>
      ))}

      {geo.zonas.map((z, i) => (
        <mesh key={`z${z.id}`} position={[z.cx, 0.01, z.cz]}>
          <boxGeometry args={[z.dx, 0.02, z.dz]} />
          <meshStandardMaterial color={COLORES_ZONA[i % COLORES_ZONA.length]} roughness={1} />
        </mesh>
      ))}
      {geo.pasillos.map((p) => (
        <mesh key={`p${p.id}`} position={[p.cx, 0.03, p.cz]}>
          <boxGeometry args={[p.dx, 0.02, p.dz]} />
          <meshStandardMaterial color={COLOR_PASILLO} roughness={1} />
        </mesh>
      ))}

      <mesh position={puerta.centro as [number, number, number]}>
        <boxGeometry args={puerta.tamano as [number, number, number]} />
        <meshStandardMaterial color={COLOR_ENTRADA} />
      </mesh>
      <Etiqueta posicion={[puerta.centro[0], 0.6, puerta.centro[2]]} texto="Entrada" />

      <group ref={grupoEstantes}>
        <Estructura items={geo.postes} color={COLOR_POSTE} />
        <Estructura items={geo.tablas} color={COLOR_TABLA} />
        <Niveles niveles={geo.niveles} estado={estado} onSeleccionar={onSeleccionar} onHover={onHover} />
      </group>

      {marcados.map((n) => (
        <Halo key={`r${n.nivelId}`} nivel={n} color={COLOR_RESALTADO} pulsa />
      ))}
      {marcadosIA.map(({ nivel }) => (
        <Halo key={`ia${nivel.nivelId}`} nivel={nivel} color={COLOR_SUGERENCIA} pulsa={nivel.nivelId === enfocado} fuerte={nivel.nivelId === enfocado} />
      ))}
      {marcadosIA.map(({ nivel, orden }) => (
        <Insignia key={`n${nivel.nivelId}`} nivel={nivel} orden={orden} fuerte={nivel.nivelId === enfocado} />
      ))}
      {elegido && <Halo key={`s${elegido.nivelId}`} nivel={elegido} color={COLOR_SELECCION} pulsa={false} />}
      {ruta && ruta.length > 0 && <RutaPiso puntos={ruta} />}

      {geo.zonas.map((z) => (
        <Etiqueta key={`tz${z.id}`} posicion={[z.cx, 0.5, z.cz + z.dz / 2 + 1]} texto={`Zona ${z.codigo}`} grande />
      ))}
      {rotulosPasillo &&
        geo.pasillos.map((p) => (
          <Etiqueta key={`tp${p.id}`} posicion={[p.cx, 0.4, p.cz]} texto={`Pasillo ${etiquetas?.pasillos[p.id] ?? p.id}`} oclusores={oclusores} />
        ))}
    </>
  )
}

export const Escena = memo(EscenaBase)
