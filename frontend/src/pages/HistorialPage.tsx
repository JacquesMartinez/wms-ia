import { History } from 'lucide-react'
import { useState } from 'react'
import type { TipoMovimiento } from '../api/dashboard'
import { useHistorial, type FiltrosHistorial, type MovimientoHistorial } from '../api/historial'
import type { ProductoBusqueda } from '../api/movimientos'
import { useAuth } from '../auth/contexto'
import { puede } from '../auth/permissions'
import { mensajeError } from '../components/comun/mensajes'
import { DialogoCorregir } from '../components/historial/DialogoCorregir'
import { TablaHistorial } from '../components/historial/TablaHistorial'
import { TIPOS_MOVIMIENTO } from '../components/historial/utils'
import { BuscadorProducto } from '../components/movimientos/BuscadorProducto'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando, Vacio } from '../components/ui/Estados'
import { botonSecundario, campo, etiqueta, panel } from '../components/ui/estilos'
import { ETIQUETA_TIPO } from '../components/ui/tiposMovimiento'
import { Paginacion } from '../components/usuarios/Paginacion'

const TAMANO = 15
const FECHA_MAXIMA = '9999-12-31'

const SIN_FILTROS: FiltrosHistorial = { tipo: '', desde: '', hasta: '', productoId: null, pagina: 1, tamano: TAMANO }

/** Historial (AC-22): los cuatro roles lo ven; "Corregir" solo admin y supervisor (AC-21). */
export function HistorialPage() {
  const { usuario } = useAuth()
  const puedeCorregir = puede(usuario?.rol, 'corregir')
  const [filtros, setFiltros] = useState<FiltrosHistorial>(SIN_FILTROS)
  const [producto, setProducto] = useState<ProductoBusqueda | null>(null)
  const [aCorregir, setACorregir] = useState<MovimientoHistorial | null>(null)
  const fechasInvertidas = filtros.desde !== '' && filtros.hasta !== '' && filtros.desde > filtros.hasta
  const { data, isPending, isError, isPlaceholderData, error } = useHistorial(fechasInvertidas ? { ...filtros, desde: '', hasta: '' } : filtros)

  const cambiar = (c: Partial<FiltrosHistorial>) => setFiltros((f) => ({ ...f, pagina: 1, ...c }))
  const hayFiltros = filtros.tipo !== '' || filtros.desde !== '' || filtros.hasta !== '' || filtros.productoId !== null

  function limpiar() {
    setProducto(null)
    setFiltros(SIN_FILTROS)
  }

  return (
    <section className="space-y-6">
      <EncabezadoPagina titulo="Historial de movimientos" descripcion="Todo lo que entró, salió o cambió de lugar. Los movimientos no se borran: se corrigen con un ajuste." />
      <div className={`${panel} grid items-end gap-4 p-5 sm:grid-cols-3 xl:grid-cols-[1fr_1fr_1fr_2fr_auto]`}>
        <label className={etiqueta}>
          Tipo
          <select className={campo} value={filtros.tipo} onChange={(e) => cambiar({ tipo: e.target.value as TipoMovimiento | '' })}>
            <option value="">Todos</option>
            {TIPOS_MOVIMIENTO.map((t) => (
              <option key={t} value={t}>{ETIQUETA_TIPO[t]}</option>
            ))}
          </select>
        </label>
        <label className={etiqueta}>
          Desde
          <input type="date" className={campo} value={filtros.desde} max={filtros.hasta || FECHA_MAXIMA} onChange={(e) => cambiar({ desde: e.target.value })} />
        </label>
        <label className={etiqueta}>
          Hasta
          <input type="date" className={campo} value={filtros.hasta} min={filtros.desde || undefined} max={FECHA_MAXIMA} onChange={(e) => cambiar({ hasta: e.target.value })} />
        </label>
        <div className="min-w-0 sm:col-span-2 xl:col-span-1">
          <BuscadorProducto flotante seleccionado={producto} onSeleccionar={(p) => { setProducto(p); cambiar({ productoId: p?.id ?? null }) }} />
        </div>
        <button type="button" className={botonSecundario} onClick={limpiar} disabled={!hayFiltros}>
          Limpiar filtros
        </button>
      </div>

      {fechasInvertidas && (
        <Aviso tono="error" rol="alert">La fecha &quot;Desde&quot; no puede ser posterior a &quot;Hasta&quot;.</Aviso>
      )}
      {(isPending || isPlaceholderData) && <Cargando>Cargando historial…</Cargando>}
      {isError && <Aviso tono="error" rol="alert">{mensajeError(error)}</Aviso>}
      {data && !isPlaceholderData && data.items.length === 0 && (
        <Vacio Icono={History}>{hayFiltros ? 'No hay movimientos con esos filtros.' : 'Aún no hay movimientos registrados.'}</Vacio>
      )}
      {data && data.items.length > 0 && <TablaHistorial movimientos={data.items} puedeCorregir={puedeCorregir} onCorregir={setACorregir} />}
      {data && data.total > 0 && (
        <Paginacion pagina={data.pagina} total={data.total} tamano={data.tamano} unidad="movimientos" onCambiar={(p) => setFiltros((f) => ({ ...f, pagina: p }))} />
      )}
      {aCorregir && <DialogoCorregir movimiento={aCorregir} onCerrar={() => setACorregir(null)} />}
    </section>
  )
}
