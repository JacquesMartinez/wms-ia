import { useState, type FormEvent } from 'react'
import { ApiError } from '../api/cliente'
import { useConfirmarSugerencia, useIgnorarSugerencia, useSugerirUbicacion, type Sugerencia } from '../api/ia'
import {
  useNiveles,
  useRegistrarMovimiento,
  useStockProducto,
  type ProductoBusqueda,
  type TipoRegistrable,
} from '../api/movimientos'
import { BuscadorProducto } from '../components/movimientos/BuscadorProducto'
import { Sugerencias } from '../components/movimientos/Sugerencias'

const TIPOS: TipoRegistrable[] = ['ENTRADA', 'SALIDA', 'TRASLADO']

function msg(e: unknown): string {
  return e instanceof ApiError ? e.message : 'No se pudo contactar con el servidor.'
}

interface OpcionNivel {
  id: number
  ruta: string
}

function SelectorNivel({ id, etiqueta, opciones, valor, onCambio, cargando }: {
  id: string
  etiqueta: string
  opciones: OpcionNivel[]
  valor: string
  onCambio: (v: string) => void
  cargando?: boolean
}) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block font-medium">{etiqueta}</label>
      <select
        id={id}
        value={valor}
        onChange={(e) => onCambio(e.target.value)}
        className="min-h-12 w-full rounded-lg border border-slate-300 bg-white p-3 text-lg"
      >
        <option value="">{cargando ? 'Cargando…' : 'Selecciona una ubicación'}</option>
        {opciones.map((o) => (
          <option key={o.id} value={o.id}>{o.ruta}</option>
        ))}
      </select>
    </div>
  )
}

export function RegistrarMovimientoPage() {
  const [tipo, setTipo] = useState<TipoRegistrable>('ENTRADA')
  const [producto, setProducto] = useState<ProductoBusqueda | null>(null)
  const [cantidad, setCantidad] = useState('')
  const [origen, setOrigen] = useState('')
  const [destino, setDestino] = useState('')
  const [sugerencia, setSugerencia] = useState<Sugerencia | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [exito, setExito] = useState<string | null>(null)

  const niveles = useNiveles()
  const stock = useStockProducto(producto && tipo !== 'ENTRADA' ? producto.id : undefined)
  const registrar = useRegistrarMovimiento()
  const sugerir = useSugerirUbicacion()
  const confirmar = useConfirmarSugerencia()
  const ignorar = useIgnorarSugerencia()

  const qty = Number(cantidad.replace(',', '.'))
  const cantidadValida = cantidad.trim() !== '' && Number.isFinite(qty) && qty > 0
  const nivelesActivos = (niveles.data ?? []).filter((n) => n.activo)
  const opcionesOrigen = (stock.data?.ubicaciones ?? []).map((u) => ({ id: u.nivel_id, ruta: `${u.ruta} (hay ${u.cantidad})` }))
  const necesitaOrigen = tipo !== 'ENTRADA'
  const necesitaDestino = tipo !== 'SALIDA'
  const puedeSugerir = tipo !== 'SALIDA' && producto !== null && cantidadValida && (tipo === 'ENTRADA' || origen !== '')
  const ocupado = registrar.isPending || sugerir.isPending || confirmar.isPending || ignorar.isPending

  function limpiarResultado() {
    setError(null)
    setExito(null)
    setSugerencia(null)
  }

  function cambiarTipo(t: TipoRegistrable) {
    setTipo(t)
    setOrigen('')
    setDestino('')
    limpiarResultado()
  }

  function alRegistrar(ev: FormEvent) {
    ev.preventDefault()
    if (!producto) return setError('Selecciona un producto.')
    if (!cantidadValida) return setError('Ingresa una cantidad mayor que cero.')
    if (necesitaOrigen && !origen) return setError('Selecciona la ubicación de origen.')
    if (necesitaDestino && !destino) return setError('Selecciona la ubicación de destino.')
    limpiarResultado()
    registrar.mutate(
      {
        tipo,
        producto_id: producto.id,
        cantidad: qty,
        ...(necesitaOrigen ? { origen_nivel_id: Number(origen) } : {}),
        ...(necesitaDestino ? { destino_nivel_id: Number(destino) } : {}),
      },
      {
        onSuccess: (m) => {
          setExito(`Movimiento #${m.id} registrado`)
          setCantidad('')
        },
        onError: (e) => setError(msg(e)),
      },
    )
  }

  function alSugerir() {
    if (!producto) return
    limpiarResultado()
    sugerir.mutate(
      { producto_id: producto.id, cantidad: qty, ...(tipo === 'TRASLADO' ? { origen_nivel_id: Number(origen) } : {}) },
      { onSuccess: setSugerencia, onError: (e) => setError(msg(e)) },
    )
  }

  function alConfirmar(nivelId: number) {
    if (!sugerencia) return
    setError(null)
    confirmar.mutate(
      { id: sugerencia.id, nivel_id: nivelId },
      {
        onSuccess: (m) => {
          setExito(`Movimiento #${m.id} registrado`)
          setSugerencia(null)
          setCantidad('')
        },
        onError: (e) => setError(e instanceof ApiError && e.status === 409 ? `No se pudo confirmar: ${e.message}` : msg(e)),
      },
    )
  }

  function alIgnorar() {
    if (!sugerencia) return
    ignorar.mutate(sugerencia.id, {
      onSuccess: () => {
        setSugerencia(null)
        setExito(null)
      },
      onError: (e) => setError(msg(e)),
    })
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h2 className="text-xl font-semibold">Registrar movimiento</h2>
      <form onSubmit={alRegistrar} className="space-y-4">
        <div role="group" aria-label="Tipo de movimiento" className="grid grid-cols-3 gap-2">
          {TIPOS.map((t) => (
            <button
              key={t}
              type="button"
              aria-pressed={tipo === t}
              onClick={() => cambiarTipo(t)}
              className={`min-h-12 rounded-lg border px-4 font-medium ${tipo === t ? 'border-slate-800 bg-slate-800 text-white' : 'border-slate-300 bg-white'}`}
            >
              {t}
            </button>
          ))}
        </div>
        <BuscadorProducto
          seleccionado={producto}
          onSeleccionar={(p) => {
            setProducto(p)
            setOrigen('')
            limpiarResultado()
          }}
        />
        <div className="space-y-1">
          <label htmlFor="cantidad" className="block font-medium">
            Cantidad{producto ? ` (${producto.unidad_medida})` : ''}
          </label>
          <input
            id="cantidad"
            inputMode="decimal"
            value={cantidad}
            onChange={(e) => {
              setCantidad(e.target.value)
              setSugerencia(null)
            }}
            className="min-h-12 w-full rounded-lg border border-slate-300 p-3 text-lg"
          />
        </div>
        {necesitaOrigen && (
          <SelectorNivel
            id="origen"
            etiqueta="Origen"
            opciones={opcionesOrigen}
            valor={origen}
            onCambio={(v) => {
              setOrigen(v)
              setSugerencia(null)
            }}
            cargando={stock.isFetching}
          />
        )}
        {necesitaOrigen && producto && stock.isSuccess && opcionesOrigen.length === 0 && (
          <p className="text-slate-500">Este producto no tiene stock en ninguna ubicación.</p>
        )}
        {necesitaDestino && (
          <SelectorNivel id="destino" etiqueta="Destino" opciones={nivelesActivos} valor={destino} onCambio={setDestino} cargando={niveles.isPending} />
        )}
        {niveles.isError && <p role="alert" className="text-red-700">No se pudieron cargar las ubicaciones.</p>}
        <div className="flex flex-wrap gap-3">
          <button type="submit" disabled={ocupado} className="min-h-12 rounded-lg bg-slate-800 px-6 font-medium text-white disabled:opacity-50">
            Registrar
          </button>
          {tipo !== 'SALIDA' && (
            <button
              type="button"
              disabled={!puedeSugerir || ocupado}
              onClick={alSugerir}
              className="min-h-12 rounded-lg border border-slate-800 px-6 font-medium disabled:opacity-50"
            >
              Sugerir con IA
            </button>
          )}
        </div>
      </form>
      {sugerir.isPending && (
        <p role="status" aria-busy="true" className="text-slate-500">La IA está buscando ubicaciones…</p>
      )}
      {error && <p role="alert" className="rounded-xl border border-red-300 bg-red-50 p-4 text-red-800">{error}</p>}
      {exito && <p role="status" className="rounded-xl border border-green-300 bg-green-50 p-4 text-green-800">{exito}</p>}
      {sugerencia && (
        <Sugerencias sugerencia={sugerencia} ocupado={ocupado} onConfirmar={alConfirmar} onIgnorar={alIgnorar} />
      )}
    </div>
  )
}
