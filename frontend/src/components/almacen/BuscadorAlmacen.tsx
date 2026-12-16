import { useQueryClient } from '@tanstack/react-query'
import { Search } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { MIN_BUSQUEDA, buscarAhora, totalDe, useBuscarEnAlmacen, type ResultadoBusqueda } from '../../api/almacen'
import { useRetraso } from '../../hooks/useRetraso'
import { num } from '../dashboard/utils'
import { Aviso } from '../ui/Aviso'
import { Cargando } from '../ui/Estados'
import { botonSecundario, campoEnFila, codigo, etiqueta } from '../ui/estilos'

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
    <section aria-label="Buscar producto en el almacén" className="space-y-3">
      <form role="search" onSubmit={alEnviar}>
        <label htmlFor="buscar-almacen" className={etiqueta}>Buscar producto (nombre o SKU)</label>
        <div className="mt-1.5 flex gap-2">
          <div className="relative min-w-0 flex-1">
            <Search aria-hidden="true" className="pointer-events-none absolute top-3.5 left-3.5 size-5 text-tinta-tenue" />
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
              className={`${campoEnFila} pl-11`}
            />
          </div>
          {(texto !== '' || hayResaltado) && (
            <button type="button" onClick={limpiar} className={botonSecundario}>
              Limpiar
            </button>
          )}
        </div>
      </form>
      {termino.length > 0 && termino.length < MIN_BUSQUEDA && abierta && (
        <p className="text-sm text-tinta-suave">Escribe al menos {MIN_BUSQUEDA} caracteres.</p>
      )}
      {esperando && <Cargando>Buscando…</Cargando>}
      {abierta && busqueda.isError && (
        <Aviso tono="error" rol="alert">
          No se pudo buscar en el almacén.{' '}
          <button type="button" onClick={() => void busqueda.refetch()} className="font-medium underline">Reintentar</button>
        </Aviso>
      )}
      {listo && items.length === 0 && (
        <p role="status" className="rounded-control bg-lienzo px-4 py-3">
          “{termino}” no está en el almacén.
        </p>
      )}
      {items.length > 0 && (
        <ul aria-label="Productos encontrados" className="divide-y divide-linea overflow-hidden rounded-control border border-linea">
          {items.map((r) => (
            <li key={r.producto.id}>
              <button
                type="button"
                onClick={() => elegir(r)}
                className="block min-h-12 w-full px-4 py-3 text-left hover:bg-marca-50"
              >
                <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <span>
                    <strong className="font-semibold">{r.producto.nombre}</strong> <span className={codigo}>{r.producto.sku}</span>
                  </span>
                  <span className="font-semibold">{num(totalDe(r))} en total</span>
                </span>
                {r.niveles.map((n) => (
                  <span key={n.nivel_id} className="block text-sm text-tinta-suave">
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
