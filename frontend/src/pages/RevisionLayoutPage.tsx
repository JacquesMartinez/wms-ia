import { lazy, Suspense, useState } from 'react'
import { ApiError } from '../api/cliente'
import { problemasDe, useBorrador, useDescartarBorrador, useProponerLayout, usePublicado, usePublicarBorrador, useSincronizacion } from '../api/layout'
import { TarjetaLayout } from '../components/layout3d/TarjetaLayout'
import { Versiones } from '../components/layout3d/Versiones'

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
  const [error, setError] = useState<string | null>(null)
  const [exito, setExito] = useState<string | null>(null)
  const ocupado = proponer.isPending || publicar.isPending || descartar.isPending
  const b = borrador.data ?? null
  // Publicar revalida contra la estructura actual: el borrador puede haber dejado de ser válido.
  const rechazo = problemasDe(publicar.error)

  function alProponer() {
    publicar.reset()
    setError(null)
    setExito(null)
    proponer.mutate(instrucciones, {
      onSuccess: () => setInstrucciones(''),
      onError: (e) => setError(msg(e)),
    })
  }

  function alPublicar() {
    setError(null)
    setExito(null)
    publicar.mutate(undefined, {
      onSuccess: (l) => setExito(`Layout v${l.version} publicado`),
      onError: (e) => setError(msg(e)),
    })
  }

  function alDescartar() {
    publicar.reset()
    setError(null)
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

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <h2 className="text-xl font-semibold">Revisión del modelo 3D</h2>
      {sync.data?.desactualizado && (
        <p role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 font-medium text-amber-900">
          {sync.data.mensaje ?? 'Layout desactualizado: genera uno nuevo'}
        </p>
      )}
      {publicado.isPending && <p role="status" className="text-slate-500">Cargando layout…</p>}
      {publicado.isError && <p role="alert" className="text-red-700">{msg(publicado.error)}</p>}
      {publicado.isSuccess &&
        (publicado.data.layout ? (
          <TarjetaLayout titulo="Layout publicado" l={publicado.data.layout} />
        ) : (
          <p className="text-slate-500">{publicado.data.mensaje ?? 'Aún no hay un layout publicado.'}</p>
        ))}

      <section aria-label="Borrador" className="space-y-3">
        <h3 className="text-lg font-semibold">Borrador</h3>
        {borrador.isPending && <p role="status" className="text-slate-500">Cargando borrador…</p>}
        {borrador.isError && <p role="alert" className="text-red-700">{msg(borrador.error)}</p>}
        {borrador.isSuccess && !b && <p className="text-slate-500">No hay un borrador. Genera una propuesta con la IA.</p>}
        {b && (
          <>
            <TarjetaLayout titulo="Borrador del layout" l={rechazo.length > 0 ? { ...b, valido: false, errores: rechazo } : b} />
            <section aria-label="Vista 3D del borrador" className="space-y-2">
              <Suspense fallback={<p role="status" aria-busy="true" className="text-slate-500">Cargando vista 3D…</p>}>
                <Visor3D layout={b.layout} className="h-[420px]" />
              </Suspense>
              <p className="text-sm text-slate-500">Vista previa del borrador, sin colores de ocupación.</p>
            </section>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                disabled={ocupado || !b.valido || b.errores.length > 0}
                onClick={alPublicar}
                className="min-h-12 rounded-lg bg-slate-800 px-6 font-medium text-white disabled:opacity-50"
              >
                Publicar
              </button>
              <button type="button" disabled={ocupado} onClick={() => setConfirmando(true)} className="min-h-12 rounded-lg border border-slate-300 px-6 font-medium disabled:opacity-50">
                Descartar
              </button>
            </div>
            {confirmando && (
              <div role="alertdialog" aria-label="Confirmar descarte" className="space-y-3 rounded-xl border border-red-300 bg-red-50 p-4">
                <p>¿Descartar el borrador v{b.version}? Esta acción no se puede deshacer.</p>
                <div className="flex gap-3">
                  <button type="button" disabled={ocupado} onClick={alDescartar} className="min-h-12 rounded-lg bg-red-700 px-6 font-medium text-white disabled:opacity-50">
                    Sí, descartar
                  </button>
                  <button type="button" onClick={() => setConfirmando(false)} className="min-h-12 rounded-lg border border-slate-300 px-6 font-medium">
                    Cancelar
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </section>

      <section aria-label="Generar propuesta" className="space-y-2">
        <label htmlFor="instrucciones" className="block font-medium">Instrucciones para la IA (opcional)</label>
        <textarea
          id="instrucciones"
          value={instrucciones}
          onChange={(e) => setInstrucciones(e.target.value)}
          maxLength={MAX_INSTRUCCIONES}
          rows={2}
          className="w-full rounded-lg border border-slate-300 p-3"
        />
        <div className="flex items-center justify-between">
          <span className="text-sm text-slate-500">{instrucciones.length}/{MAX_INSTRUCCIONES}</span>
          <button type="button" disabled={ocupado} onClick={alProponer} className="min-h-12 rounded-lg border border-slate-800 px-6 font-medium disabled:opacity-50">
            Generar con IA
          </button>
        </div>
        {proponer.isPending && (
          <p role="status" aria-busy="true" className="text-slate-500">La IA está proponiendo el layout…</p>
        )}
      </section>

      {error && <p role="alert" className="rounded-xl border border-red-300 bg-red-50 p-4 text-red-800">{error}</p>}
      {exito && <p role="status" className="rounded-xl border border-green-300 bg-green-50 p-4 text-green-800">{exito}</p>}
      <Versiones />
    </div>
  )
}
