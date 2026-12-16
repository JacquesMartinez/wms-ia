import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { MIN_BUSQUEDA, buscarAhora, totalDe, useBuscarEnAlmacen, type ResultadoBusqueda } from '../../api/almacen'
import { useRetraso } from '../../hooks/useRetraso'
import { num } from '../dashboard/utils'

/** Espera tras la última tecla antes de pedir la búsqueda. */
export const RETRASO_BUSQUEDA_MS = 300
const SIN_ITEMS: ResultadoBusqueda[] = []

interface Props {
  /** `termino` es el texto buscado: con él la página mantiene el resultado al día. */
  onElegir: (r: ResultadoBusqueda, termino: string) => void
  /** La búsqueda terminó sin productos en el almacén: la página quita lo resaltado. */
  onSinResultados: () => void
  onLimpiar: () => void
  /** Hay algo resaltado o elegido que "Limpiar" puede quitar. */
  hayResaltado: boolean
}

/** Buscador del Almacén 3D (AC-44): nombre o SKU; Enter elige si hay un solo producto. */
export function BuscadorAlmacen({ onElegir, onSinResultados, onLimpiar, hayResaltado }: Props) {
  const qc = useQueryClient()
  const [texto, setTexto] = useState('')
  const [abierta, setAbierta] = useState(false)
  const [consulta, setConsulta] = useRetraso(texto.trim(), RETRASO_BUSQUEDA_MS)
  const termino = texto.trim()
  const busqueda = useBuscarEnAlmacen(abierta ? consulta : '')
  // Cada tecla o Enter invalida los Enter anteriores: una respuesta vieja nunca elige nada.
  const turno = useRef(0)
  // Las funciones de la página no tienen identidad estable: se leen por ref para no relanzar el efecto.
  const alSinResultados = useRef(onSinResultados)
  useEffect(() => {
    alSinResultados.current = onSinResultados
  })

  // Solo se muestra lo que corresponde al texto actual: nada de respuestas de un término anterior.
  const listo = abierta && termino.length >= MIN_BUSQUEDA && consulta === termino && busqueda.isSuccess
  const items = listo ? busqueda.data : SIN_ITEMS
  const esperando = abierta && termino.length >= MIN_BUSQUEDA && !listo && !busqueda.isError

  useEffect(() => {
    if (listo && items.length === 0) alSinResultados.current()
  }, [listo, items.length, consulta])

  function elegir(r: ResultadoBusqueda) {
    turno.current += 1
    setAbierta(false)
    setTexto(r.producto.nombre)
    onElegir(r, termino)
  }

  function alEnviar(ev: FormEvent) {
    ev.preventDefault()
    if (termino.length < MIN_BUSQUEDA) return
    const mio = ++turno.current
    setConsulta(termino)
    setAbierta(true)
    buscarAhora(qc, termino).then(
      (r) => {
        if (mio === turno.current && r.length === 1) elegir(r[0])
      },
      () => undefined, // el error lo muestra la propia búsqueda (Reintentar)
    )
  }

  function limpiar() {
    turno.current += 1
    setTexto('')
    setConsulta('')
    setAbierta(false)
    onLimpiar()
  }

  return (
    <section aria-label="Buscar producto en el almacén" className="space-y-2">
      <form role="search" onSubmit={alEnviar} className="space-y-1">
        <label htmlFor="buscar-almacen" className="block font-medium">Buscar producto (nombre o SKU)</label>
        <div className="flex gap-2">
          <input
            id="buscar-almacen"
            type="search"
            value={texto}
            autoComplete="off"
            placeholder="Ej.: filtro de aceite o FIL-001"
            onChange={(e) => {
              turno.current += 1
              setTexto(e.target.value)
              setAbierta(true)
            }}
            className="min-h-12 min-w-0 flex-1 rounded-lg border border-slate-300 bg-white p-3 text-lg"
          />
          {(texto !== '' || hayResaltado) && (
            <button type="button" onClick={limpiar} className="min-h-12 shrink-0 rounded-lg border border-slate-300 bg-white px-4 font-medium">
              Limpiar
            </button>
          )}
        </div>
      </form>
      {termino.length > 0 && termino.length < MIN_BUSQUEDA && abierta && (
        <p className="text-sm text-slate-500">Escribe al menos {MIN_BUSQUEDA} caracteres.</p>
      )}
      {esperando && <p role="status" aria-busy="true" className="text-slate-500">Buscando…</p>}
      {abierta && busqueda.isError && (
        <p role="alert" className="rounded-lg border border-red-300 bg-red-50 p-3 text-red-800">
          No se pudo buscar en el almacén.{' '}
          <button type="button" onClick={() => void busqueda.refetch()} className="font-medium underline">Reintentar</button>
        </p>
      )}
      {listo && items.length === 0 && (
        <p role="status" className="rounded-lg border border-slate-300 bg-white p-3">
          “{termino}” no está en el almacén.
        </p>
      )}
      {items.length > 0 && (
        <ul aria-label="Productos encontrados" className="space-y-2">
          {items.map((r) => (
            <li key={r.producto.id}>
              <button
                type="button"
                onClick={() => elegir(r)}
                className="block min-h-12 w-full rounded-lg border border-slate-300 bg-white p-3 text-left hover:bg-slate-50"
              >
                <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <span>
                    <strong>{r.producto.nombre}</strong> <span className="text-slate-500">{r.producto.sku}</span>
                  </span>
                  <span className="font-semibold">{num(totalDe(r))} en total</span>
                </span>
                {r.niveles.map((n) => (
                  <span key={n.nivel_id} className="block text-sm text-slate-600">
                    {n.ruta} · {num(n.cantidad)}
                  </span>
                ))}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
