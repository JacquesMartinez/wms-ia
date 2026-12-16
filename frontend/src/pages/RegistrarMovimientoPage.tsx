import { LoaderCircle, Sparkles } from 'lucide-react'
import { useMemo, useRef, useState, type FormEvent } from 'react'
import { ApiError } from '../api/cliente'
import { MAX_SUGERIDAS, useConfirmarSugerencia, useIgnorarSugerencia, useSugerirUbicacion, type Sugerencia } from '../api/ia'
import {
  useNiveles,
  useRegistrarMovimiento,
  useStockProducto,
  type ProductoBusqueda,
  type TipoRegistrable,
} from '../api/movimientos'
import { BuscadorProducto } from '../components/movimientos/BuscadorProducto'
import { Sugerencias } from '../components/movimientos/Sugerencias'
import { VisorSugerencias } from '../components/movimientos/VisorSugerencias'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando } from '../components/ui/Estados'
import { botonPrimario, botonSecundario, campo, etiqueta as claseEtiqueta, panel } from '../components/ui/estilos'
import { COMO_PALABRA, ICONO_TIPO } from '../components/ui/tiposMovimiento'

const TIPOS: { tipo: TipoRegistrable; ayuda: string }[] = [
  { tipo: 'ENTRADA', ayuda: 'Llega al almacén' },
  { tipo: 'SALIDA', ayuda: 'Sale del almacén' },
  { tipo: 'TRASLADO', ayuda: 'Cambia de lugar' },
]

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
    <div className="min-w-0">
      <label htmlFor={id} className={claseEtiqueta}>{etiqueta}</label>
      <select
        id={id}
        value={valor}
        onChange={(e) => onCambio(e.target.value)}
        className={campo}
      >
        <option value="">{cargando ? 'Cargando…' : 'Selecciona una ubicación'}</option>
        {opciones.map((o) => (
          <option key={o.id} value={o.id}>{o.ruta}</option>
        ))}
      </select>
    </div>
  )
}

function SelectorTipo({ valor, onCambio }: { valor: TipoRegistrable; onCambio: (t: TipoRegistrable) => void }) {
  return (
    <div role="group" aria-label="Tipo de movimiento" className="grid grid-cols-3 gap-2 sm:gap-3">
      {TIPOS.map(({ tipo, ayuda }) => {
        const Icono = ICONO_TIPO[tipo]
        const activo = valor === tipo
        return (
          <button
            key={tipo}
            type="button"
            aria-pressed={activo}
            onClick={() => onCambio(tipo)}
            className={`flex min-h-12 flex-col items-center gap-1 rounded-control border p-3 text-center transition-colors sm:items-start sm:p-4 sm:text-left ${
              activo ? 'border-marca-600 bg-marca-50 ring-1 ring-marca-600' : 'border-borde bg-white hover:bg-lienzo'
            }`}
          >
            <Icono aria-hidden="true" className={`size-6 ${activo ? 'text-marca-600' : 'text-tinta-tenue'}`} />
            <span className={`${COMO_PALABRA} font-semibold`}>{tipo}</span>
            <span aria-hidden="true" className="text-sm text-tinta-tenue max-sm:hidden">{ayuda}</span>
          </button>
        )
      })}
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
  // Visor 3D de las sugerencias: tarjeta señalada (puntero o foco), nivel fijado con un clic en el 3D
  // y, tras confirmar, el nivel que recibió el movimiento (el visor sigue abierto para ver el cambio).
  const [pasando, setPasando] = useState<number | null>(null)
  const [fijado, setFijado] = useState<number | null>(null)
  const [confirmado, setConfirmado] = useState<{ nivelId: number; ruta: string; orden: number } | null>(null)
  // Cada cambio del formulario invalida la sugerencia en curso: una respuesta tardía no se puede confirmar
  // con datos que ya no están en pantalla (el movimiento es inmutable, RN-04).
  const turno = useRef(0)
  const zonaSugerencias = useRef<HTMLDivElement>(null)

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
    turno.current += 1
    setError(null)
    setExito(null)
    setSugerencia(null)
    setConfirmado(null)
    setPasando(null)
    setFijado(null)
  }

  /** Cambió la cantidad o el origen: lo sugerido antes ya no corresponde. */
  function descartarSugerencia() {
    turno.current += 1
    setSugerencia(null)
    setConfirmado(null)
  }

  const sugeridos = useMemo(() => {
    if (sugerencia) return sugerencia.propuestas.slice(0, MAX_SUGERIDAS).map((p, i) => ({ nivelId: p.nivel_id, orden: i + 1 }))
    return confirmado ? [{ nivelId: confirmado.nivelId, orden: confirmado.orden }] : []
  }, [sugerencia, confirmado])
  const verVisor = sugeridos.length > 0
  const enfocado = confirmado ? confirmado.nivelId : (pasando ?? fijado)

  // Clic en un nivel sugerido del 3D: se destaca su tarjeta (y se lleva a la vista).
  function alPulsarNivel(nivelId: number | null) {
    if (nivelId === null || !sugerencia || !sugeridos.some((s) => s.nivelId === nivelId)) return
    setFijado(nivelId)
    const tarjeta = zonaSugerencias.current?.querySelector(`[data-nivel-id="${nivelId}"]`)
    if (tarjeta && 'scrollIntoView' in tarjeta) tarjeta.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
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
    const mio = turno.current
    sugerir.mutate(
      { producto_id: producto.id, cantidad: qty, ...(tipo === 'TRASLADO' ? { origen_nivel_id: Number(origen) } : {}) },
      {
        onSuccess: (s) => {
          if (mio === turno.current) setSugerencia(s)
          else setError('Cambiaste los datos mientras la IA respondía. Vuelve a pedir la sugerencia.')
        },
        onError: (e) => setError(msg(e)),
      },
    )
  }

  function alConfirmar(nivelId: number) {
    if (!sugerencia) return
    setError(null)
    confirmar.mutate(
      { id: sugerencia.id, nivel_id: nivelId },
      {
        onSuccess: (m) => {
          const i = sugerencia.propuestas.findIndex((p) => p.nivel_id === nivelId)
          setConfirmado({ nivelId, ruta: sugerencia.propuestas[i]?.ruta ?? `Nivel ${nivelId}`, orden: i + 1 })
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
    <div
      ref={zonaSugerencias}
      className={`mx-auto flex flex-col gap-6 ${verVisor ? 'max-w-7xl lg:grid lg:grid-cols-2' : 'max-w-3xl'}`}
    >
      <div className="min-w-0 space-y-6 lg:col-start-1 lg:row-start-1">
        <EncabezadoPagina titulo="Registrar movimiento" descripcion="Un movimiento registrado no se edita: revisa los datos antes de guardar." />
        <form onSubmit={alRegistrar} className={`${panel} space-y-5 p-5 sm:p-6`}>
          <SelectorTipo valor={tipo} onCambio={cambiarTipo} />
          <BuscadorProducto
            seleccionado={producto}
            onSeleccionar={(p) => {
              setProducto(p)
              setOrigen('')
              limpiarResultado()
            }}
          />
          <div>
            <label htmlFor="cantidad" className={claseEtiqueta}>
              Cantidad{producto ? ` (${producto.unidad_medida})` : ''}
            </label>
            <input
              id="cantidad"
              inputMode="decimal"
              autoComplete="off"
              value={cantidad}
              onChange={(e) => {
                setCantidad(e.target.value)
                descartarSugerencia()
              }}
              className={`${campo} max-w-56 text-lg font-semibold tabular-nums`}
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
                descartarSugerencia()
              }}
              cargando={stock.isFetching}
            />
          )}
          {necesitaOrigen && producto && stock.isSuccess && opcionesOrigen.length === 0 && (
            <Aviso tono="alerta">Este producto no tiene stock en ninguna ubicación.</Aviso>
          )}
          {necesitaDestino && (
            <SelectorNivel id="destino" etiqueta="Destino" opciones={nivelesActivos} valor={destino} onCambio={setDestino} cargando={niveles.isPending} />
          )}
          {niveles.isError && <Aviso tono="error" rol="alert">No se pudieron cargar las ubicaciones.</Aviso>}
          <div className="flex flex-wrap gap-3 border-t border-linea pt-5">
            <button type="submit" disabled={ocupado} className={`${botonPrimario} px-6`}>
              Registrar
            </button>
            {tipo !== 'SALIDA' && (
              <button type="button" disabled={!puedeSugerir || ocupado} onClick={alSugerir} className={botonSecundario}>
                {sugerir.isPending ? <LoaderCircle aria-hidden="true" className="size-5 animate-spin" /> : <Sparkles aria-hidden="true" className="size-5 text-cyan-700" />}
                Sugerir con IA
              </button>
            )}
          </div>
        </form>
        {sugerir.isPending && <Cargando>La IA está buscando ubicaciones…</Cargando>}
        {error && <Aviso tono="error" rol="alert">{error}</Aviso>}
        {exito && <Aviso tono="exito" rol="status">{exito}</Aviso>}
      </div>
      {sugerencia && (
        <div className="order-3 min-w-0 lg:order-none lg:col-start-1 lg:row-start-2">
          <Sugerencias
            sugerencia={sugerencia}
            ocupado={ocupado}
            enfocado={enfocado}
            onEnfocar={setPasando}
            onConfirmar={alConfirmar}
            onIgnorar={alIgnorar}
          />
        </div>
      )}
      {/* El visor queda a la derecha (fijo al hacer scroll) y, en pantallas chicas, entre el formulario y las tarjetas. */}
      {verVisor && (
        <div className="order-2 min-w-0 lg:sticky lg:top-8 lg:order-none lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:self-start">
          <VisorSugerencias sugeridos={sugeridos} enfocado={enfocado} onSeleccionar={alPulsarNivel} confirmado={confirmado} />
          {confirmado && (
            <button
              type="button"
              onClick={() => setConfirmado(null)}
              className={`${botonSecundario} mt-3`}
            >
              Cerrar vista 3D
            </button>
          )}
        </div>
      )}
    </div>
  )
}
