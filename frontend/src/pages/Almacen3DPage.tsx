import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useEstadoAlmacen, useEtiquetas, useSincronizarVersionLayout } from '../api/almacen'
import { ApiError } from '../api/cliente'
import { useEventosAlmacen } from '../api/eventos'
import { usePublicado, useSincronizacion } from '../api/layout'
import { useAuth } from '../auth/contexto'
import { puede } from '../auth/permissions'
import { parsearNiveles } from '../almacen3d/niveles'
import type { Layout } from '../almacen3d/types'
import Visor3D from '../almacen3d/Visor3D'
import { IndicadorVivo } from '../components/almacen/IndicadorVivo'
import { Leyenda } from '../components/almacen/Leyenda'
import { PanelNivel } from '../components/almacen/PanelNivel'

const AVISO_SIN_LAYOUT = 'Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta.'

function mensaje(e: unknown): string {
  return e instanceof ApiError ? e.message : 'No se pudo contactar con el servidor.'
}

function niveloEnLayout(layout: Layout, id: number): boolean {
  return layout.estantes.some((e) => e.niveles.some((n) => n.nivel_id === id))
}

export function Almacen3DPage() {
  const { usuario } = useAuth()
  const esAdmin = puede(usuario?.rol, 'revision3d')
  const [params, setParams] = useSearchParams()
  const [seleccionado, setSeleccionado] = useState<number | null>(null)

  const publicado = usePublicado()
  const conexion = useEventosAlmacen()
  const hayLayout = publicado.data?.layout != null
  // Con SSE conectado no hay polling; con SSE caído, polling cada 3 s (P-21).
  const estado = useEstadoAlmacen(conexion === 'conectado', hayLayout)
  const sync = useSincronizacion(esAdmin)
  const etiquetas = useEtiquetas()

  const layoutOut = publicado.data?.layout ?? null
  useSincronizarVersionLayout(layoutOut?.version ?? null, estado.data?.layout_version)

  const claveNiveles = params.get('niveles')
  const pedidos = useMemo(() => parsearNiveles(claveNiveles), [claveNiveles])
  const resaltados = useMemo(
    () => (layoutOut ? pedidos.filter((id) => niveloEnLayout(layoutOut.layout, id)) : []),
    [pedidos, layoutOut],
  )

  function quitarResaltado() {
    const p = new URLSearchParams(params)
    p.delete('niveles')
    setParams(p, { replace: true })
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-xl font-semibold">Almacén 3D</h2>
        <IndicadorVivo estado={conexion} />
        {layoutOut && <span className="text-sm text-slate-500">Layout v{layoutOut.version}</span>}
      </div>

      {esAdmin && sync.data?.desactualizado && sync.data.publicado && (
        <p role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 font-medium text-amber-900">
          {sync.data.mensaje ?? 'Layout desactualizado: genera uno nuevo'}{' '}
          <Link to="/almacen/revision" className="underline">Ir a la revisión del modelo 3D</Link>
        </p>
      )}

      {publicado.isPending && <p role="status" aria-busy="true" className="text-slate-500">Cargando el almacén…</p>}
      {publicado.isError && (
        <div className="space-y-2">
          <p role="alert" className="rounded-xl border border-red-300 bg-red-50 p-4 text-red-800">{mensaje(publicado.error)}</p>
          <button type="button" onClick={() => void publicado.refetch()} className="min-h-12 rounded-lg border border-slate-300 px-4 font-medium">
            Reintentar
          </button>
        </div>
      )}

      {publicado.isSuccess && !layoutOut && (
        <p role="status" className="rounded-xl border border-sky-200 bg-sky-50 p-4 text-sky-900">
          {publicado.data.mensaje ?? AVISO_SIN_LAYOUT}
        </p>
      )}

      {layoutOut && (
        <>
          <Leyenda conResaltados={resaltados.length > 0} />
          {estado.isError && !estado.data && (
            <p role="alert" className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-amber-900">
              No se pudo cargar la ocupación: {mensaje(estado.error)}{' '}
              <button type="button" onClick={() => void estado.refetch()} className="font-medium underline">Reintentar</button>
            </p>
          )}
          {pedidos.length > 0 && (
            <p role="status" className="flex flex-wrap items-center gap-3 rounded-lg border border-fuchsia-200 bg-fuchsia-50 p-3 text-fuchsia-900">
              {resaltados.length > 0
                ? `Resaltando ${resaltados.length} ${resaltados.length === 1 ? 'nivel' : 'niveles'} en el almacén.`
                : 'Ninguno de los niveles pedidos aparece en el modelo 3D publicado.'}
              <button type="button" onClick={quitarResaltado} className="min-h-12 rounded-lg border border-fuchsia-300 bg-white px-4 font-medium">
                Quitar resaltado
              </button>
            </p>
          )}
          <div className="flex flex-col gap-3 lg:flex-row">
            <div className="min-w-0 flex-1">
              <Visor3D
                layout={layoutOut.layout}
                estado={estado.data ?? null}
                resaltados={resaltados}
                seleccionado={seleccionado}
                onSeleccionar={setSeleccionado}
                etiquetas={etiquetas}
                className="h-[65vh] min-h-[420px] lg:h-[calc(100vh-15rem)]"
              />
            </div>
            {seleccionado !== null && <PanelNivel key={seleccionado} nivelId={seleccionado} onCerrar={() => setSeleccionado(null)} />}
          </div>
        </>
      )}
    </div>
  )
}
