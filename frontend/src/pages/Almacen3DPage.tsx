import { useCallback, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  useElegidoAlDia, useEstadoAlmacen, useEtiquetas, useRutaAlmacen, useSincronizarVersionLayout, type ResultadoBusqueda,
} from '../api/almacen'
import { ApiError } from '../api/cliente'
import { useEventosAlmacen } from '../api/eventos'
import { usePublicado, useSincronizacion } from '../api/layout'
import { useAuth } from '../auth/contexto'
import { puede } from '../auth/permissions'
import { parsearNiveles } from '../almacen3d/niveles'
import Visor3D from '../almacen3d/Visor3D'
import { BuscadorAlmacen } from '../components/almacen/BuscadorAlmacen'
import { IndicadorVivo } from '../components/almacen/IndicadorVivo'
import { Leyenda } from '../components/almacen/Leyenda'
import { PanelNivel } from '../components/almacen/PanelNivel'
import { InfoRuta, ProductoEncontrado } from '../components/almacen/ProductoEncontrado'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando } from '../components/ui/Estados'
import { botonSecundario, panel } from '../components/ui/estilos'

const AVISO_SIN_LAYOUT = 'Aún no hay un modelo 3D publicado. Un administrador debe revisar y publicar una propuesta.'

function mensaje(e: unknown): string {
  return e instanceof ApiError ? e.message : 'No se pudo contactar con el servidor.'
}

export function Almacen3DPage() {
  const { usuario } = useAuth()
  const esAdmin = puede(usuario?.rol, 'revision3d')
  const [params, setParams] = useSearchParams()
  const [seleccionado, setSeleccionado] = useState<number | null>(null)
  // Búsqueda (AC-44): producto elegido, nivel hacia el que va la ruta y origen "Estoy aquí" (null = entrada).
  const [eleccion, setEleccion] = useState<{ resultado: ResultadoBusqueda; termino: string } | null>(null)
  const [destinoElegido, setDestinoElegido] = useState<number | null>(null)
  const [origen, setOrigen] = useState<{ id: number; ruta: string | null } | null>(null)

  const publicado = usePublicado()
  const conexion = useEventosAlmacen()
  const hayLayout = publicado.data?.layout != null
  // Con SSE conectado no hay polling; con SSE caído, polling cada 3 s (P-21).
  const estado = useEstadoAlmacen(conexion === 'conectado', hayLayout)
  const elegido = useElegidoAlDia(eleccion, estado.dataUpdatedAt)
  const sync = useSincronizacion(esAdmin)
  const etiquetas = useEtiquetas()

  const layoutOut = publicado.data?.layout ?? null
  useSincronizarVersionLayout(layoutOut?.version ?? null, estado.data?.layout_version)

  const claveNiveles = params.get('niveles')
  const pedidos = useMemo(() => parsearNiveles(claveNiveles), [claveNiveles])
  const enModelo = useMemo(() => {
    const ids = new Set<number>()
    for (const e of layoutOut?.layout.estantes ?? []) for (const n of e.niveles) ids.add(n.nivel_id)
    return ids
  }, [layoutOut])
  // Buscar reemplaza al resaltado de `?niveles=`; limpiar lo quita.
  const resaltados = useMemo(() => {
    const ids = elegido ? elegido.niveles.map((n) => n.nivel_id) : pedidos
    return ids.filter((id) => enModelo.has(id))
  }, [elegido, pedidos, enModelo])

  // La ruta va al nivel elegido (por defecto el primero) o, con `?niveles=` de un solo nivel, a ese.
  const destino = elegido ? (destinoElegido !== null && resaltados.includes(destinoElegido) ? destinoElegido : (resaltados[0] ?? null)) : resaltados.length === 1 ? resaltados[0] : null
  const yaAhi = destino !== null && origen?.id === destino
  const rutaQ = useRutaAlmacen(yaAhi ? null : destino, origen?.id ?? null, layoutOut?.version ?? null)
  const puntosRuta = useMemo(() => (rutaQ.data?.encontrada ? rutaQ.data.puntos : null), [rutaQ.data])

  const quitarNiveles = useCallback(() => {
    if (!params.has('niveles')) return
    const p = new URLSearchParams(params)
    p.delete('niveles')
    setParams(p, { replace: true })
  }, [params, setParams])

  const alElegir = useCallback((resultado: ResultadoBusqueda, termino: string) => {
    setEleccion({ resultado, termino })
    setDestinoElegido(null)
    quitarNiveles()
  }, [quitarNiveles])

  const alLimpiar = useCallback(() => {
    setEleccion(null)
    setDestinoElegido(null)
    quitarNiveles()
  }, [quitarNiveles])

  return (
    <div className="space-y-5">
      <EncabezadoPagina
        titulo="Almacén 3D"
        junto={<IndicadorVivo estado={conexion} />}
        acciones={layoutOut && <p className="text-sm text-tinta-tenue">Layout v{layoutOut.version}</p>}
      />

      {esAdmin && sync.data?.desactualizado && sync.data.publicado && (
        <Aviso tono="alerta" rol="alert">
          {sync.data.mensaje ?? 'Layout desactualizado: genera uno nuevo'}{' '}
          <Link to="/almacen/revision" className="font-medium underline">Ir a la revisión del modelo 3D</Link>
        </Aviso>
      )}

      {publicado.isPending && <Cargando>Cargando el almacén…</Cargando>}
      {publicado.isError && (
        <Aviso tono="error" rol="alert" accion={<button type="button" onClick={() => void publicado.refetch()} className={botonSecundario}>Reintentar</button>}>
          {mensaje(publicado.error)}
        </Aviso>
      )}

      {publicado.isSuccess && !layoutOut && <Aviso tono="info" rol="status">{publicado.data.mensaje ?? AVISO_SIN_LAYOUT}</Aviso>}

      {/* Buscar a la derecha y el visor al lado; en pantallas chicas: buscar, visor y detalle. */}
      {layoutOut && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_22rem] lg:grid-rows-[auto_1fr] lg:items-start xl:grid-cols-[minmax(0,1fr)_24rem]">
          <div className={`${panel} space-y-4 p-5 lg:col-start-2 lg:row-start-1`}>
            <BuscadorAlmacen onElegir={alElegir} onSinResultados={alLimpiar} onLimpiar={alLimpiar} hayResaltado={elegido !== null || pedidos.length > 0} />
            {elegido && <ProductoEncontrado resultado={elegido} enModelo={enModelo} destino={destino} onDestino={setDestinoElegido} />}
            {!elegido && pedidos.length > 0 && (
              <Aviso tono="resaltado" rol="status" accion={<button type="button" onClick={alLimpiar} className={botonSecundario}>Quitar resaltado</button>}>
                {resaltados.length > 0
                  ? `Resaltando ${resaltados.length} ${resaltados.length === 1 ? 'nivel' : 'niveles'} en el almacén.`
                  : 'Ninguno de los niveles pedidos aparece en el modelo 3D publicado.'}
              </Aviso>
            )}
            {origen && (
              <div className="space-y-3 rounded-control bg-lienzo p-4">
                <p>Estoy aquí: <strong>{origen.ruta ?? `Nivel ${origen.id}`}</strong></p>
                <button type="button" onClick={() => setOrigen(null)} className={botonSecundario}>
                  Volver a la entrada
                </button>
              </div>
            )}
            {yaAhi && <Aviso tono="ruta" rol="status">Ya estás en este nivel.</Aviso>}
            {destino !== null && !yaAhi && (
              <InfoRuta ruta={rutaQ} desde={origen ? (origen.ruta ?? `Nivel ${origen.id}`) : null} mensajeError={mensaje} />
            )}
          </div>

          <div className="min-w-0 space-y-3 lg:sticky lg:top-8 lg:col-start-1 lg:row-span-2 lg:row-start-1">
            {estado.isError && !estado.data && (
              <Aviso tono="alerta" rol="alert">
                No se pudo cargar la ocupación: {mensaje(estado.error)}{' '}
                <button type="button" onClick={() => void estado.refetch()} className="font-medium underline">Reintentar</button>
              </Aviso>
            )}
            <Visor3D
              layout={layoutOut.layout}
              estado={estado.data ?? null}
              resaltados={resaltados}
              ruta={puntosRuta}
              seleccionado={seleccionado}
              onSeleccionar={setSeleccionado}
              etiquetas={etiquetas}
              className="h-[60dvh] min-h-[420px] lg:h-[calc(100dvh-11.5rem)]"
            />
            <Leyenda conResaltados={resaltados.length > 0} conRuta={puntosRuta !== null} />
          </div>

          <div className="lg:col-start-2 lg:row-start-2">
            {seleccionado !== null ? (
              <PanelNivel
                key={seleccionado}
                nivelId={seleccionado}
                onCerrar={() => setSeleccionado(null)}
                onEstoyAqui={(id, ruta) => setOrigen({ id, ruta })}
                esOrigen={origen?.id === seleccionado}
              />
            ) : (
              <p className="px-1 text-sm text-tinta-tenue">Toca un nivel del almacén para ver qué guarda y sus últimos movimientos.</p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
