import { PackagePlus, PackageSearch, Search } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useCategorias, useProductos, type FiltrosProductos, type Producto } from '../api/productos'
import { mensajeError } from '../components/comun/mensajes'
import { ConfirmarEstadoProducto } from '../components/productos/ConfirmarEstadoProducto'
import { FormProducto } from '../components/productos/FormProducto'
import { TablaProductos } from '../components/productos/TablaProductos'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando, Vacio } from '../components/ui/Estados'
import { botonPrimario, campo, enlaceSecundario, etiqueta } from '../components/ui/estilos'
import { Paginacion } from '../components/usuarios/Paginacion'
import { useRetraso } from '../hooks/useRetraso'

const TAMANO = 15
const RETRASO_MS = 300

/** Catálogo de productos (HU-05, HU-06; AC-07, AC-08, AC-11, AC-60): admin y supervisor. */
export function ProductosPage() {
  const [texto, setTexto] = useState('')
  const [q] = useRetraso(texto.trim(), RETRASO_MS)
  const [filtros, setFiltros] = useState<Omit<FiltrosProductos, 'q'>>({ categoria: '', activo: 'true', pagina: 1, tamano: TAMANO })
  const [form, setForm] = useState<{ editando: Producto | null } | null>(null)
  const [aConfirmar, setAConfirmar] = useState<Producto | null>(null)
  const [creado, setCreado] = useState<Producto | null>(null)
  const { data, isPending, isError, error, isPlaceholderData } = useProductos({ ...filtros, q })
  const categorias = useCategorias()
  const cambiar = (c: Partial<FiltrosProductos>) => setFiltros((f) => ({ ...f, pagina: 1, ...c }))
  // Al desactivar lo último de una página, esa página deja de existir: se muestra la última que queda.
  if (data && !isPlaceholderData && data.total > 0 && data.items.length === 0) {
    const ultima = Math.ceil(data.total / data.tamano)
    if (filtros.pagina > ultima) setFiltros((f) => ({ ...f, pagina: ultima }))
  }
  // La categoría filtrada puede desaparecer al corregir su nombre: el selector diría "Todas" con el filtro aún puesto.
  if (filtros.categoria && categorias.data && !categorias.data.includes(filtros.categoria)) cambiar({ categoria: '' })
  const filtrando = q !== '' || filtros.categoria !== '' || filtros.activo !== 'true'

  function abrir(editando: Producto | null) {
    setCreado(null)
    setForm({ editando })
  }

  return (
    <section className="space-y-6">
      <EncabezadoPagina
        titulo="Productos"
        descripcion="Qué se guarda en el almacén: medidas, peso y stock mínimo de cada producto."
        acciones={(
          <button type="button" className={botonPrimario} onClick={() => abrir(null)}>
            <PackagePlus aria-hidden="true" className="size-5" />
            Nuevo producto
          </button>
        )}
      />

      {creado && (
        <Aviso tono="exito" rol="status" accion={<Link to="/movimientos/nuevo" className={enlaceSecundario}>Registrar entrada</Link>}>
          {creado.sku} · {creado.nombre} registrado. Para darle stock, registra su entrada.
        </Aviso>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)]">
        <div className="sm:col-span-2 lg:col-span-1">
          <label htmlFor="prod-q" className={etiqueta}>Buscar por SKU o nombre</label>
          <div className="relative">
            <Search aria-hidden="true" className="pointer-events-none absolute bottom-3.5 left-3.5 size-5 text-tinta-tenue" />
            <input id="prod-q" type="search" autoComplete="off" className={`${campo} pl-11`} value={texto} onChange={(e) => { setTexto(e.target.value); cambiar({}) }} />
          </div>
        </div>
        <label className={etiqueta}>
          Categoría
          <select className={campo} value={filtros.categoria} onChange={(e) => cambiar({ categoria: e.target.value })}>
            <option value="">Todas</option>
            {categorias.data?.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <label className={etiqueta}>
          Estado
          <select className={campo} value={filtros.activo} onChange={(e) => cambiar({ activo: e.target.value as FiltrosProductos['activo'] })}>
            <option value="true">Activos</option>
            <option value="false">Inactivos</option>
            <option value="">Todos</option>
          </select>
        </label>
      </div>

      {form && (
        <FormProducto
          editando={form.editando}
          onCerrar={() => setForm(null)}
          onGuardado={(p) => { if (!form.editando) setCreado(p); setForm(null) }}
        />
      )}
      {aConfirmar && <ConfirmarEstadoProducto producto={aConfirmar} onCerrar={() => setAConfirmar(null)} />}

      {isPending && <Cargando>Cargando productos…</Cargando>}
      {isError && <Aviso tono="error" rol="alert">{mensajeError(error)}</Aviso>}
      {data && data.items.length === 0 && (
        <Vacio Icono={PackageSearch}>{filtrando ? 'No hay productos con esos filtros.' : 'Aún no hay productos. Registra el primero con “Nuevo producto”.'}</Vacio>
      )}
      {data && data.items.length > 0 && <TablaProductos productos={data.items} onEditar={abrir} onCambiarEstado={setAConfirmar} />}
      {data && data.total > 0 && <Paginacion unidad="productos" pagina={data.pagina} total={data.total} tamano={data.tamano} onCambiar={(pagina) => setFiltros((f) => ({ ...f, pagina }))} />}
    </section>
  )
}
