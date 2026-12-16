import { lazy, Suspense } from 'react'
import type { NivelSugerido } from '../../almacen3d/types'
import { useEstadoAlmacen, useEtiquetas } from '../../api/almacen'
import { ApiError } from '../../api/cliente'
import { useEventosAlmacen } from '../../api/eventos'
import { usePublicado } from '../../api/layout'
import { Leyenda } from '../almacen/Leyenda'
import { CLASE_COLOR, pct1 } from '../dashboard/utils'

// Carga diferida: three.js solo se descarga cuando llega una sugerencia (no va en el bundle de la página).
const Visor3D = lazy(() => import('../../almacen3d/Visor3D'))

interface Props {
  sugeridos: readonly NivelSugerido[]
  enfocado: number | null
  onSeleccionar: (nivelId: number | null) => void
  /** Tras confirmar: nivel que recibió el movimiento y su ruta, para mostrar su ocupación actual. */
  confirmado?: { nivelId: number; ruta: string } | null
}

const AVISO_SIN_LAYOUT = 'Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta.'

/**
 * Visor con las ubicaciones sugeridas por la IA (AC-46). Solo muestra: no crea ningún movimiento (RN-07).
 * Mantiene el SSE y el estado de ocupación: tras confirmar se ve el cambio de color del nivel.
 */
export function VisorSugerencias({ sugeridos, enfocado, onSeleccionar, confirmado = null }: Props) {
  const publicado = usePublicado()
  const conexion = useEventosAlmacen()
  const layout = publicado.data?.layout ?? null
  const estado = useEstadoAlmacen(conexion === 'conectado', layout !== null)
  const etiquetas = useEtiquetas()

  if (publicado.isPending) return <p role="status" aria-busy="true" className="text-slate-500">Cargando el almacén…</p>
  if (publicado.isError) {
    return (
      <p role="status" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-amber-900">
        No se pudo cargar la vista 3D: {publicado.error instanceof ApiError ? publicado.error.message : 'sin conexión con el servidor.'}{' '}
        Puedes confirmar con las tarjetas.
      </p>
    )
  }
  if (!layout) {
    return (
      <p role="status" className="rounded-xl border border-sky-200 bg-sky-50 p-3 text-sky-900">
        {publicado.data.mensaje ?? AVISO_SIN_LAYOUT}
      </p>
    )
  }

  const dibujados = new Set(layout.layout.estantes.flatMap((e) => e.niveles.map((n) => n.nivel_id)))
  const sinDibujar = sugeridos.filter((s) => !dibujados.has(s.nivelId)).map((s) => s.orden)
  const nivel = confirmado ? estado.data?.niveles.find((n) => n.nivel_id === confirmado.nivelId) : undefined
  return (
    <section aria-label="Ubicaciones sugeridas en el almacén" className="space-y-2">
      {/* Arriba, para que se vea sin bajar la página. */}
      {confirmado && (
        <p role="status" className={`rounded-lg border-l-4 p-3 ${nivel ? CLASE_COLOR[nivel.color] : 'border-slate-400 bg-slate-50 text-slate-800'}`}>
          {nivel ? (
            <>Así quedó {confirmado.ruta}: <strong>{pct1(nivel.ocupacion_pct)}</strong> de ocupación.</>
          ) : (
            <>Actualizando la ocupación de {confirmado.ruta}…</>
          )}
        </p>
      )}
      {sinDibujar.length > 0 && (
        <p role="status" className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-amber-900">
          {sinDibujar.length === 1 ? `La ubicación ${sinDibujar[0]} no aparece` : `Las ubicaciones ${sinDibujar.join(' y ')} no aparecen`} en el
          modelo 3D publicado.
        </p>
      )}
      <Leyenda conResaltados={false} conSugeridos />
      <Suspense fallback={<p role="status" aria-busy="true" className="text-slate-500">Cargando vista 3D…</p>}>
        <Visor3D
          layout={layout.layout}
          estado={estado.data ?? null}
          sugeridos={sugeridos}
          enfocado={enfocado}
          onSeleccionar={onSeleccionar}
          etiquetas={etiquetas}
          className="h-[340px] sm:h-[420px] lg:h-[calc(100vh-14rem)] lg:min-h-[420px]"
        />
      </Suspense>
    </section>
  )
}
