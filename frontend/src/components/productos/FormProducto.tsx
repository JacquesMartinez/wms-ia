import { useState, type FormEvent } from 'react'
import { useActualizarProducto, useCategorias, useCrearProducto, type Producto, type ProductoDatos } from '../../api/productos'
import { mensajeError } from '../comun/mensajes'
import { num } from '../dashboard/utils'
import { CampoNumero, CampoTexto, PieFormulario } from '../ui/Formulario'
import { Modal } from '../ui/Modal'

const UNIDADES = ['unidad', 'caja', 'par', 'juego', 'kit', 'botella', 'bidón', 'litro', 'kg', 'metro']
const leyenda = 'mb-3 font-semibold text-tinta'

interface Props {
  editando: Producto | null
  onCerrar: () => void
  onGuardado: (p: Producto) => void
}

function iniciar(p: Producto | null) {
  return {
    nombre: p?.nombre ?? '',
    categoria: p?.categoria ?? '',
    unidad_medida: p?.unidad_medida ?? 'unidad',
    largo_m: String(p?.largo_m ?? ''),
    ancho_m: String(p?.ancho_m ?? ''),
    alto_m: String(p?.alto_m ?? ''),
    peso_kg: String(p?.peso_kg ?? ''),
    stock_minimo: String(p?.stock_minimo ?? 0),
    permite_decimales: p?.permite_decimales ?? false,
  }
}

/** Solo lo que cambió: no pisa lo que otra persona haya editado mientras tanto. */
function diferencias(p: Producto, d: ProductoDatos): Partial<ProductoDatos> {
  return Object.fromEntries(Object.entries(d).filter(([k, v]) => p[k as keyof ProductoDatos] !== v))
}

export function FormProducto({ editando, onCerrar, onGuardado }: Props) {
  const crear = useCrearProducto()
  const actualizar = useActualizarProducto()
  const categorias = useCategorias()
  const [sku, setSku] = useState('')
  const [f, setF] = useState(() => iniciar(editando))
  const [error, setError] = useState<string | null>(null)
  const guardando = crear.isPending || actualizar.isPending
  const volumen = Number(f.largo_m) * Number(f.ancho_m) * Number(f.alto_m)
  const cambiar = (clave: keyof typeof f) => (v: string) => setF((a) => ({ ...a, [clave]: v }))

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setError(null)
    const datos: ProductoDatos = {
      nombre: f.nombre.trim(),
      categoria: f.categoria.trim(),
      unidad_medida: f.unidad_medida.trim(),
      largo_m: Number(f.largo_m),
      ancho_m: Number(f.ancho_m),
      alto_m: Number(f.alto_m),
      peso_kg: Number(f.peso_kg),
      stock_minimo: Number(f.stock_minimo),
      permite_decimales: f.permite_decimales,
    }
    try {
      onGuardado(
        editando
          ? await actualizar.mutateAsync({ id: editando.id, cambios: diferencias(editando, datos) })
          : await crear.mutateAsync({ sku: sku.trim(), ...datos }),
      )
    } catch (err) {
      setError(mensajeError(err))
    }
  }

  return (
    <Modal titulo={editando ? `Editar ${editando.sku}` : 'Nuevo producto'} onCerrar={guardando ? undefined : onCerrar}>
      <form onSubmit={enviar} className="space-y-6" aria-label="Formulario de producto">
        <fieldset className="space-y-4">
          <legend className="sr-only">Identificación</legend>
          {!editando && <CampoTexto etiqueta="SKU" valor={sku} onCambiar={setSku} max={40} ayuda="Código único. Después no se puede cambiar." />}
          <CampoTexto etiqueta="Nombre" valor={f.nombre} onCambiar={cambiar('nombre')} max={150} />
          <div className="grid gap-4 sm:grid-cols-2">
            <CampoTexto etiqueta="Categoría" valor={f.categoria} onCambiar={cambiar('categoria')} max={60} opciones={categorias.data ?? []} idOpciones="prod-categorias" />
            <CampoTexto etiqueta="Unidad de medida" valor={f.unidad_medida} onCambiar={cambiar('unidad_medida')} max={20} opciones={UNIDADES} idOpciones="prod-unidades" />
          </div>
        </fieldset>

        <fieldset>
          <legend className={leyenda}>Tamaño y peso de una unidad</legend>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <CampoNumero etiqueta="Largo (m)" valor={f.largo_m} onCambiar={cambiar('largo_m')} paso={0.0001} />
            <CampoNumero etiqueta="Ancho (m)" valor={f.ancho_m} onCambiar={cambiar('ancho_m')} paso={0.0001} />
            <CampoNumero etiqueta="Alto (m)" valor={f.alto_m} onCambiar={cambiar('alto_m')} paso={0.0001} />
            <CampoNumero etiqueta="Peso (kg)" valor={f.peso_kg} onCambiar={cambiar('peso_kg')} paso={0.001} />
          </div>
          <p className="mt-2 text-sm text-tinta-tenue">
            {volumen > 0 ? `Ocupa ${num(volumen * 1000)} litros (${volumen.toLocaleString('es-ES', { maximumFractionDigits: 6 })} m³). ` : ''}
            Con estos datos el sistema sabe cuánto cabe en cada nivel.
          </p>
        </fieldset>

        <fieldset className="space-y-4">
          <legend className={leyenda}>Control de stock</legend>
          <div className="grid gap-4 sm:grid-cols-2 sm:items-end">
            <CampoNumero etiqueta="Stock mínimo (avisa por debajo)" valor={f.stock_minimo} onCambiar={cambiar('stock_minimo')} paso={f.permite_decimales ? 0.001 : 1} min={0} />
            <label className="flex min-h-12 items-center gap-3">
              <input type="checkbox" className="size-5 shrink-0 accent-marca-600" checked={f.permite_decimales} onChange={(e) => setF((a) => ({ ...a, permite_decimales: e.target.checked }))} />
              Admite cantidades con decimales
            </label>
          </div>
        </fieldset>

        <PieFormulario error={error} guardando={guardando} onCerrar={onCerrar} />
      </form>
    </Modal>
  )
}
