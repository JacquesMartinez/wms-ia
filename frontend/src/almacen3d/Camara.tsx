import { OrbitControls } from '@react-three/drei'
import { useThree } from '@react-three/fiber'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, type ComponentRef } from 'react'
import { Vector3 } from 'three'
import { calcularVista, limitarObjetivo, type CajaMundo } from './geometria'
import type { AlmacenLayout } from './types'

interface Props {
  almacen: AlmacenLayout
  /** Caja a encuadrar (niveles resaltados); null = todo el almacén. */
  foco: CajaMundo | null
  /** Cambia cada vez que el usuario pide "Restablecer vista". */
  reinicio: number
  /** Elemento que recibe el teclado (el contenedor del visor, con tabIndex). */
  teclado: HTMLElement | null
}

const ARRIBA = new Vector3(0, 1, 0)

/** Cámara orbital limitada al almacén (AC-50) con teclado: flechas mueven, Mayús+flechas giran, +/- acercan. */
export function Camara({ almacen, foco, reinicio, teclado }: Props) {
  const controles = useRef<ComponentRef<typeof OrbitControls>>(null)
  const camara = useThree((s) => s.camera)
  const get = useThree((s) => s.get)
  // Límites de zoom para cualquier proporción de pantalla (también vertical, en tablet).
  const limites = useMemo(() => calcularVista(almacen, 0.5, null), [almacen])

  // Encuadre inicial y al restablecer o cambiar el foco; NO al cambiar el tamaño de la ventana.
  useLayoutEffect(() => {
    const { width, height } = get().size
    const v = calcularVista(almacen, height > 0 ? width / height : 1.6, foco)
    camara.position.set(...v.posicion)
    controles.current?.target.set(...v.objetivo)
    controles.current?.update()
  }, [almacen, foco, reinicio, camara, get])

  // Mantener el objetivo dentro del almacén: el desplazamiento se detiene en el borde.
  const limitar = useCallback(() => {
    const c = controles.current
    if (!c) return
    const t = c.target
    const [x, y, z] = limitarObjetivo([t.x, t.y, t.z], almacen)
    if (x === t.x && y === t.y && z === t.z) return
    const delta = new Vector3(x - t.x, y - t.y, z - t.z)
    t.add(delta)
    camara.position.add(delta)
  }, [almacen, camara])

  useEffect(() => {
    if (!teclado) return
    function alPulsar(ev: KeyboardEvent) {
      const c = controles.current
      if (!c) return
      const t = c.target
      const desde = camara.position.clone().sub(t)
      const dist = desde.length()
      const paso = Math.max(1, dist * 0.08)
      const adelante = new Vector3(-desde.x, 0, -desde.z).normalize()
      const derecha = new Vector3().crossVectors(adelante, ARRIBA)
      let manejado = true
      switch (ev.key) {
        case 'ArrowUp':
        case 'ArrowDown':
        case 'ArrowLeft':
        case 'ArrowRight': {
          if (ev.shiftKey) {
            const giro = ev.key === 'ArrowLeft' ? 0.15 : ev.key === 'ArrowRight' ? -0.15 : 0
            desde.applyAxisAngle(ARRIBA, giro)
            camara.position.copy(t).add(desde)
          } else {
            const m = new Vector3()
            if (ev.key === 'ArrowUp') m.add(adelante)
            if (ev.key === 'ArrowDown') m.sub(adelante)
            if (ev.key === 'ArrowRight') m.add(derecha)
            if (ev.key === 'ArrowLeft') m.sub(derecha)
            m.multiplyScalar(paso)
            t.add(m)
            camara.position.add(m)
          }
          break
        }
        case '+':
        case '=':
        case '-':
        case '_': {
          const f = ev.key === '+' || ev.key === '=' ? 0.85 : 1 / 0.85
          const nueva = Math.min(Math.max(dist * f, c.minDistance), c.maxDistance)
          camara.position.copy(t).add(desde.setLength(nueva))
          break
        }
        default:
          manejado = false
      }
      if (!manejado) return
      ev.preventDefault()
      limitar()
      c.update()
    }
    teclado.addEventListener('keydown', alPulsar)
    return () => teclado.removeEventListener('keydown', alPulsar)
  }, [teclado, camara, limitar])

  return (
    <OrbitControls
      ref={controles}
      makeDefault
      enableDamping
      dampingFactor={0.12}
      minDistance={limites.distanciaMin}
      maxDistance={limites.distanciaMax}
      maxPolarAngle={Math.PI / 2 - 0.05}
      screenSpacePanning={false}
      onChange={limitar}
    />
  )
}
