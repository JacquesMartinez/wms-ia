import { Canvas } from '@react-three/fiber'
import { Component, useCallback, useMemo, useState, type ReactNode } from 'react'
import { Camara } from './Camara'
import { Escena } from './Escena'
import { FOV, cajaConPuntos, cajaDeNiveles, construirEscena, type InstanciaNivel } from './geometria'
import type { EstadoAlmacen, Etiquetas, Layout, NivelSugerido, PuntoRuta } from './types'

export interface Visor3DProps {
  /** Layout publicado (o el borrador en la revisión): es lo único que se dibuja. */
  layout: Layout
  /** Ocupación en vivo; sin él los niveles se pintan en gris neutro. */
  estado?: EstadoAlmacen | null
  /** Niveles resaltados (búsqueda, "Ver en 3D"): contorno pulsante y la cámara los encuadra. Pasar un arreglo estable (useMemo). */
  resaltados?: number[]
  /** Niveles sugeridos por la IA (hasta 3), con estilo propio y número; distinto del resaltado de búsqueda. Arreglo estable. */
  sugeridos?: readonly NivelSugerido[]
  /** Nivel sugerido destacado (tarjeta señalada o nivel pulsado). */
  enfocado?: number | null
  /** Ruta a dibujar sobre el piso: solo los puntos que devuelve la API. Arreglo estable. */
  ruta?: readonly PuntoRuta[] | null
  seleccionado?: number | null
  onSeleccionar?: (nivelId: number | null) => void
  etiquetas?: Etiquetas
  /** Alto del contenedor; por defecto ocupa el alto disponible. */
  className?: string
}

const SIN_RESALTADOS: number[] = []
const SIN_SUGERIDOS: readonly NivelSugerido[] = []

/** Si el navegador no tiene WebGL, el visor muestra un aviso en lugar de romper la página. */
class FronteraVisor extends Component<{ children: ReactNode }, { fallo: boolean }> {
  state = { fallo: false }
  static getDerivedStateFromError() {
    return { fallo: true }
  }
  render() {
    if (!this.state.fallo) return this.props.children
    return (
      <p role="alert" className="flex h-full items-center justify-center p-6 text-center text-red-800">
        No se pudo iniciar la vista 3D. Revisa que el navegador tenga WebGL activado.
      </p>
    )
  }
}

function Visor3DBase({
  layout, estado = null, resaltados = SIN_RESALTADOS, sugeridos = SIN_SUGERIDOS, enfocado = null, ruta = null, seleccionado = null,
  onSeleccionar, etiquetas, className = 'h-[70vh] min-h-[420px]',
}: Visor3DProps) {
  // La geometría depende solo del layout: un cambio de estado no la reconstruye.
  const geo = useMemo(() => construirEscena(layout), [layout])
  const [verTodo, setVerTodo] = useState(false)
  const [reinicio, setReinicio] = useState(0)
  const [hover, setHover] = useState<InstanciaNivel | null>(null)
  const [contenedor, setContenedor] = useState<HTMLDivElement | null>(null)

  // La cámara encuadra todo lo marcado: resaltados de búsqueda y sugerencias de la IA.
  const marcados = useMemo(() => [...resaltados, ...sugeridos.map((s) => s.nivelId)], [resaltados, sugeridos])
  const cajaMarcados = useMemo(() => cajaDeNiveles(geo.niveles, marcados), [geo.niveles, marcados])
  // Con ruta, el encuadre incluye también su recorrido (de la entrada al nivel) para verla completa.
  const cajaFoco = useMemo(() => (cajaMarcados ? cajaConPuntos(cajaMarcados, ruta) : null), [cajaMarcados, ruta])
  const foco = verTodo ? null : cajaFoco
  const hayFoco = cajaMarcados !== null

  const alSeleccionar = useCallback((id: number) => onSeleccionar?.(id), [onSeleccionar])
  const restablecer = () => {
    setVerTodo(false)
    setReinicio((n) => n + 1)
  }
  const mostrarTodo = () => {
    setVerTodo(true)
    setReinicio((n) => n + 1)
  }
  const estante = hover ? (etiquetas?.estantes[hover.estanteId] ?? String(hover.estanteId)) : null

  return (
    <div
      ref={setContenedor}
      tabIndex={0}
      role="application"
      aria-label="Almacén en 3D. Flechas: mover. Mayús y flechas: girar. Más y menos: acercar y alejar."
      className={`relative w-full overflow-hidden rounded-xl border border-slate-300 bg-slate-100 outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${className}`}
    >
      <FronteraVisor>
        <Canvas
          dpr={[1, 2]}
          camera={{ fov: FOV, near: 0.1, far: 1000 }}
          onPointerMissed={() => onSeleccionar?.(null)}
        >
          <Escena
            layout={layout}
            geo={geo}
            estado={estado}
            resaltados={resaltados}
            sugeridos={sugeridos}
            enfocado={enfocado}
            ruta={ruta}
            seleccionado={seleccionado}
            etiquetas={etiquetas}
            onSeleccionar={alSeleccionar}
            onHover={setHover}
          />
          <Camara almacen={layout.almacen} foco={foco} reinicio={reinicio} teclado={contenedor} />
        </Canvas>
      </FronteraVisor>
      <div className="absolute right-3 top-3 z-40 flex flex-col items-end gap-2">
        <button type="button" onClick={restablecer} className="min-h-12 rounded-lg border border-slate-300 bg-white/95 px-4 font-medium shadow-sm">
          Restablecer vista
        </button>
        {hayFoco && !verTodo && (
          <button type="button" onClick={mostrarTodo} className="min-h-12 rounded-lg border border-slate-300 bg-white/95 px-4 font-medium shadow-sm">
            Ver todo el almacén
          </button>
        )}
      </div>
      {hover && (
        <p className="pointer-events-none absolute left-3 top-3 rounded-lg bg-slate-900/85 px-3 py-1 text-sm text-white">
          Estante {estante} › Nivel {hover.numero}
        </p>
      )}
      <p className="pointer-events-none absolute bottom-2 left-3 hidden rounded bg-white/80 px-2 py-1 text-xs text-slate-600 sm:block">
        Arrastrar: girar · Rueda: acercar · Clic derecho: mover · Teclado: flechas, + y −
      </p>
    </div>
  )
}

export const Visor3D = Visor3DBase
export default Visor3D
