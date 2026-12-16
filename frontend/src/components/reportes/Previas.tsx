import type { ReporteDisponibilidad, ReporteReposicion } from '../../api/reportes'
import { num } from '../dashboard/utils'
import { codigo, panel } from '../ui/estilos'

/** La vista previa muestra solo el comienzo; el archivo descargado lleva todas las filas. */
export const FILAS_PREVIA = 50

function Recorte({ mostradas, total }: { mostradas: number; total: number }) {
  if (total <= mostradas) return null
  return <p className="text-sm text-tinta-tenue">Vista previa de las primeras {mostradas} de {total} filas. El archivo descargado incluye todas.</p>
}

export function PreviaDisponibilidad({ datos }: { datos: ReporteDisponibilidad }) {
  const filas = datos.filas.slice(0, FILAS_PREVIA)
  return (
    <div className="space-y-3">
      <div className={`${panel} overflow-x-auto`}>
        <table className="tabla [&_td]:align-top">
          <caption className="sr-only">Vista previa del reporte de disponibilidad</caption>
          <thead>
            <tr>
              <th scope="col">SKU</th>
              <th scope="col">Producto</th>
              <th scope="col">Categoría</th>
              <th scope="col">Ubicaciones</th>
              <th scope="col" className="num">Total</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.sku}>
                <td className={`${codigo} whitespace-nowrap`}>{f.sku}</td>
                <td className="font-medium">{f.nombre}</td>
                <td className="text-tinta-suave">{f.categoria}</td>
                <td className="text-sm">
                  {f.ubicaciones.length === 0 ? (
                    <span className="text-tinta-tenue">Sin stock</span>
                  ) : (
                    <ul>
                      {f.ubicaciones.map((u) => (
                        <li key={u.ruta}>{u.ruta}: <strong>{num(u.cantidad)}</strong></li>
                      ))}
                    </ul>
                  )}
                </td>
                <td className="num font-semibold">{num(f.total)} <span className="text-xs font-normal text-tinta-tenue">{f.unidad_medida}</span></td>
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
    <div className="space-y-3">
      <p className="text-sm text-tinta-suave">Cantidad a reponer = stock mínimo × {num(datos.factor)} − stock actual (solo productos bajo el mínimo).</p>
      <div className={`${panel} overflow-x-auto`}>
        <table className="tabla [&_td]:align-top">
          <caption className="sr-only">Vista previa del reporte de reposición</caption>
          <thead>
            <tr>
              <th scope="col">SKU</th>
              <th scope="col">Producto</th>
              <th scope="col" className="num">Stock actual</th>
              <th scope="col" className="num">Stock mínimo</th>
              <th scope="col" className="num">Cantidad a reponer</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.sku}>
                <td className={`${codigo} whitespace-nowrap`}>{f.sku}</td>
                <td className="font-medium">{f.nombre}</td>
                <td className="num">{num(f.stock_total)}</td>
                <td className="num">{num(f.stock_minimo)}</td>
                <td className="num font-semibold">{num(f.cantidad_sugerida)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Recorte mostradas={filas.length} total={datos.filas.length} />
    </div>
  )
}
