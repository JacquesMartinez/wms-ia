import { Box, Sparkles } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'
import { ApiError } from '../api/cliente'
import { problemasDe, useBorrador, useDescartarBorrador, useProponerLayout, usePublicado, usePublicarBorrador, useSincronizacion } from '../api/layout'
import { TarjetaLayout } from '../components/layout3d/TarjetaLayout'
import { Versiones } from '../components/layout3d/Versiones'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando, Vacio } from '../components/ui/Estados'
import { areaTexto, botonPeligro, botonPrimario, botonSecundario, etiqueta, panel, tituloPanel } from '../components/ui/estilos'
import { Modal } from '../components/ui/Modal'

// Carga diferida: three.js no va en el bundle inicial.
const Visor3D = lazy(() => import('../almacen3d/Visor3D'))

const MAX_INSTRUCCIONES = 500

function msg(e: unknown): string {
  return e instanceof ApiError ? e.message : 'No se pudo contactar con el servidor.'
}

export function RevisionLayoutPage() {
  const sync = useSincronizacion()
  const publicado = usePublicado()
  const borrador = useBorrador()
  const proponer = useProponerLayout()
  const publicar = usePublicarBorrador()
  const descartar = useDescartarBorrador()
  const [instrucciones, setInstrucciones] = useState('')
  const [confirmando, setConfirmando] = useState(false)
  // Cada resultado se muestra junto al botón que lo produjo: arriba de la página no se vería.
  const [error, setError] = useState<string | null>(null)
  const [errorGenerar, setErrorGenerar] = useState<string | null>(null)
  const [exito, setExito] = useState<string | null>(null)
  const ocupado = proponer.isPending || publicar.isPending || descartar.isPending
  const b = borrador.data ?? null
  // Publicar revalida contra la estructura actual: el borrador puede haber dejado de ser válido.
  const rechazo = problemasDe(publicar.error)

  function alProponer() {
    publicar.reset()
    setError(null)
    setErrorGenerar(null)
    setExito(null)
    proponer.mutate(instrucciones, {
      onSuccess: () => setInstrucciones(''),
      onError: (e) => setErrorGenerar(msg(e)),
    })
  }

  function alPublicar() {
    setError(null)
    setErrorGenerar(null)
    setExito(null)
    publicar.mutate(undefined, {
      onSuccess: (l) => setExito(`Layout v${l.version} publicado`),
      onError: (e) => setError(msg(e)),
    })
  }

  function alDescartar() {
    publicar.reset()
    setError(null)
    setErrorGenerar(null)
    setExito(null)
    descartar.mutate(undefined, {
      onSuccess: () => {
        setConfirmando(false)
        setExito('Borrador descartado')
      },
      onError: (e) => {
        setConfirmando(false)
        setError(msg(e))
      },
    })
  }

  // Encima de los botones: debajo podría quedar fuera de la pantalla.
  const resultado = (
    <>
      {error && <Aviso tono="error" rol="alert">{error}</Aviso>}
      {exito && <Aviso tono="exito" rol="status">{exito}</Aviso>}
    </>
  )

  return (
    <div className="space-y-6">
      <EncabezadoPagina titulo="Revisión del modelo 3D" descripcion="La IA propone la distribución del almacén; solo se ve en el Almacén 3D cuando tú la publicas." />
      {sync.data?.desactualizado && (
        <Aviso tono="alerta" rol="alert">{sync.data.mensaje ?? 'Layout desactualizado: genera uno nuevo'}</Aviso>
      )}

      <div className="grid gap-6 xl:grid-cols-[3fr_2fr] xl:items-start">
        <section aria-label="Borrador" className={`${panel} space-y-5 p-5 sm:p-6`}>
          <h3 className={tituloPanel}>Borrador</h3>
          {borrador.isPending && <Cargando>Cargando borrador…</Cargando>}
          {borrador.isError && <Aviso tono="error" rol="alert">{msg(borrador.error)}</Aviso>}
          {borrador.isSuccess && !b && <Vacio Icono={Box} compacto>No hay un borrador. Genera una propuesta con la IA.</Vacio>}
          {b && (
            <>
              <section aria-label="Vista 3D del borrador" className="space-y-2">
                <Suspense fallback={<Cargando>Cargando vista 3D…</Cargando>}>
                  <Visor3D layout={b.layout} className="h-[420px]" />
                </Suspense>
                <p className="text-sm text-tinta-tenue">Vista previa del borrador, sin colores de ocupación.</p>
              </section>
              <TarjetaLayout plana titulo="Borrador del layout" l={rechazo.length > 0 ? { ...b, valido: false, errores: rechazo } : b} />
              {resultado}
              <div className="flex flex-wrap gap-3">
                <button type="button" disabled={ocupado || !b.valido || b.errores.length > 0} onClick={alPublicar} className={`${botonPrimario} px-6`}>
                  Publicar
                </button>
                <button type="button" disabled={ocupado} onClick={() => setConfirmando(true)} className={botonSecundario}>
                  Descartar
                </button>
              </div>
              {confirmando && (
                <Modal titulo="Descartar borrador" rol="alertdialog" nombre="Confirmar descarte" onCerrar={ocupado ? undefined : () => setConfirmando(false)}>
                  <p>¿Descartar el borrador v{b.version}? Esta acción no se puede deshacer.</p>
                  <div className="flex flex-wrap justify-end gap-3">
                    <button type="button" onClick={() => setConfirmando(false)} className={botonSecundario}>
                      Cancelar
                    </button>
                    <button type="button" disabled={ocupado} onClick={alDescartar} className={botonPeligro}>
                      Sí, descartar
                    </button>
                  </div>
                </Modal>
              )}
            </>
          )}
          {!b && resultado}
          <section aria-label="Generar propuesta" className="space-y-3 border-t border-linea pt-5">
            <div>
              <label htmlFor="instrucciones" className={etiqueta}>Instrucciones para la IA (opcional)</label>
              <textarea
                id="instrucciones"
                value={instrucciones}
                onChange={(e) => setInstrucciones(e.target.value)}
                maxLength={MAX_INSTRUCCIONES}
                rows={2}
                className={areaTexto}
              />
            </div>
            {errorGenerar && <Aviso tono="error" rol="alert">{errorGenerar}</Aviso>}
            <div className="flex items-center justify-between">
              <span className="text-sm text-tinta-tenue tabular-nums">{instrucciones.length}/{MAX_INSTRUCCIONES}</span>
              <button type="button" disabled={ocupado} onClick={alProponer} className={b ? botonSecundario : botonPrimario}>
                <Sparkles aria-hidden="true" className="size-5" />
                Generar con IA
              </button>
            </div>
            {proponer.isPending && <Cargando>La IA está proponiendo el layout…</Cargando>}
          </section>
        </section>

        <div className="space-y-6">
          {publicado.isPending && <Cargando>Cargando layout…</Cargando>}
          {publicado.isError && <Aviso tono="error" rol="alert">{msg(publicado.error)}</Aviso>}
          {publicado.isSuccess &&
            (publicado.data.layout ? (
              <TarjetaLayout titulo="Layout publicado" l={publicado.data.layout} />
            ) : (
              <Aviso tono="info">{publicado.data.mensaje ?? 'Aún no hay un layout publicado.'}</Aviso>
            ))}
          <Versiones />
        </div>
      </div>
    </div>
  )
}
