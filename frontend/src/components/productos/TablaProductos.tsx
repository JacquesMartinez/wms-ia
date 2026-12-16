import { Archive, ArchiveRestore, Pencil } from 'lucide-react'
import type { Producto } from '../../api/productos'
import { kg, num } from '../dashboard/utils'
import { botonIcono, botonSecundario, codigo, panel } from '../ui/estilos'

const medida = (n: number) => n.toLocaleString('es-ES', { maximumFractionDigits: 4 })

interface Acciones {
  onEditar: (p: Producto) => void
  onCambiarEstado: (p: Producto) => void
}

function Fila({ p, onEditar, onCambiarEstado }: { p: Producto } & Acciones) {
  const accion = p.activo ? 'Desactivar' : 'Activar'
  return (
    <tr>
      <td>
        <p className="font-medium text-balance">{p.nombre}</p>
        <p className={codigo}>{p.sku}</p>
        {!p.activo && <p className="mt-1 w-fit rounded-full bg-slate-100 px-2.5 py-0.5 text-sm font-medium text-slate-700">Inactivo</p>}
      </td>
      <td className="max-md:hidden">{p.categoria}</td>
      <td className="whitespace-nowrap tabular-nums max-xl:hidden">
        <p>{medida(p.largo_m)} × {medida(p.ancho_m)} × {medida(p.alto_m)} m</p>
        <p className="text-sm text-tinta-tenue">{kg(p.peso_kg)}</p>
      </td>
      <td className="num">
        <p className={`text-lg font-semibold ${p.activo && p.bajo_minimo ? 'text-red-700' : ''}`}>{num(p.stock_total)}</p>
        <p className="text-sm text-tinta-tenue">{p.unidad_medida}</p>
        {p.activo && p.bajo_minimo && <p className="text-sm font-medium text-red-700">Bajo mínimo</p>}
      </td>
      <td className="num max-sm:hidden">{num(p.stock_minimo)}</td>
      <td>
        <div className="flex justify-end gap-1">
          <button type="button" className={`${botonSecundario} max-sm:px-3`} aria-label={`Editar ${p.sku}`} onClick={() => onEditar(p)}>
            <Pencil aria-hidden="true" className="size-4" />
            <span className="max-sm:hidden">Editar</span>
          </button>
          <button type="button" className={botonIcono} aria-label={`${accion} ${p.sku}`} title={accion} onClick={() => onCambiarEstado(p)}>
            {p.activo ? <Archive aria-hidden="true" className="size-5" /> : <ArchiveRestore aria-hidden="true" className="size-5" />}
          </button>
        </div>
      </td>
    </tr>
  )
}

export function TablaProductos({ productos, ...acciones }: { productos: Producto[] } & Acciones) {
  return (
    <div className={`${panel} overflow-x-auto`}>
      <table className="tabla">
        <thead>
          <tr>
            <th scope="col">Producto</th>
            <th scope="col" className="max-md:hidden">Categoría</th>
            <th scope="col" className="max-xl:hidden">Medidas y peso</th>
            <th scope="col" className="num">Stock</th>
            <th scope="col" className="num max-sm:hidden">Mínimo</th>
            <th scope="col" className="num">Acciones</th>
          </tr>
        </thead>
        <tbody>
          {productos.map((p) => <Fila key={p.id} p={p} {...acciones} />)}
        </tbody>
      </table>
    </div>
  )
}
