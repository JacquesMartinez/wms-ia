import type { ReporteDisponibilidad, ReporteReposicion } from '../../api/reportes'
import { num } from '../dashboard/utils'

/** La vista previa muestra solo el comienzo; el archivo descargado lleva todas las filas. */
export const FILAS_PREVIA = 50

function Recorte({ mostradas, total }: { mostradas: number; total: number }) {
  if (total <= mostradas) return null
  return <p className="text-sm text-slate-500">Vista previa de las primeras {mostradas} de {total} filas. El archivo descargado incluye todas.</p>
}

export function PreviaDisponibilidad({ datos }: { datos: ReporteDisponibilidad }) {
  const filas = datos.filas.slice(0, FILAS_PREVIA)
  return (
    <div className="space-y-2">
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left">
          <caption className="sr-only">Vista previa del reporte de disponibilidad</caption>
          <thead className="bg-slate-50 text-sm text-slate-600">
            <tr>
              <th scope="col" className="px-3 py-3 font-medium">SKU</th>
              <th scope="col" className="px-3 py-3 font-medium">Producto</th>
              <th scope="col" className="px-3 py-3 font-medium">Categoría</th>
              <th scope="col" className="px-3 py-3 font-medium">Ubicaciones</th>
              <th scope="col" className="px-3 py-3 text-right font-medium">Total</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.sku} className="border-t border-slate-100 align-top">
                <td className="whitespace-nowrap px-3 py-3 font-medium">{f.sku}</td>
                <td className="px-3 py-3">{f.nombre}</td>
                <td className="px-3 py-3">{f.categoria}</td>
                <td className="px-3 py-3 text-sm">
                  {f.ubicaciones.length === 0 ? (
                    <span className="text-slate-500">Sin stock</span>
                  ) : (
                    <ul>
                      {f.ubicaciones.map((u) => (
                        <li key={u.ruta}>{u.ruta}: <strong>{num(u.cantidad)}</strong></li>
                      ))}
                    </ul>
                  )}
                </td>
                <td className="px-3 py-3 text-right font-semibold">{num(f.total)} <span className="text-xs font-normal text-slate-500">{f.unidad_medida}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Recorte mostradas={filas.length} total={datos.filas.length} />
    </div>
  )
}

export function PreviaReposicion({ datos }: { datos: ReporteReposicion }) {
  const filas = datos.filas.slice(0, FILAS_PREVIA)
  return (
    <div className="space-y-2">
      <p className="text-sm text-slate-600">Cantidad a reponer = stock mínimo × {num(datos.factor)} − stock actual (solo productos bajo el mínimo).</p>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left">
          <caption className="sr-only">Vista previa del reporte de reposición</caption>
          <thead className="bg-slate-50 text-sm text-slate-600">
            <tr>
              <th scope="col" className="px-3 py-3 font-medium">SKU</th>
              <th scope="col" className="px-3 py-3 font-medium">Producto</th>
              <th scope="col" className="px-3 py-3 text-right font-medium">Stock actual</th>
              <th scope="col" className="px-3 py-3 text-right font-medium">Stock mínimo</th>
              <th scope="col" className="px-3 py-3 text-right font-medium">Cantidad a reponer</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.sku} className="border-t border-slate-100">
                <td className="whitespace-nowrap px-3 py-3 font-medium">{f.sku}</td>
                <td className="px-3 py-3">{f.nombre}</td>
                <td className="px-3 py-3 text-right">{num(f.stock_total)}</td>
                <td className="px-3 py-3 text-right">{num(f.stock_minimo)}</td>
                <td className="px-3 py-3 text-right font-semibold">{num(f.cantidad_sugerida)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Recorte mostradas={filas.length} total={datos.filas.length} />
    </div>
  )
}
