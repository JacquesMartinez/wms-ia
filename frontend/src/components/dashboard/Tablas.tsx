import type { Alerta, MovimientoReciente } from '../../api/dashboard'
import { fechaLocal, num } from './utils'

const th = 'px-3 py-2 text-left font-medium'
const td = 'px-3 py-2'

export function TablaAlertas({ alertas }: { alertas: Alerta[] }) {
  return (
    <section aria-label="Alertas de stock mínimo" className="rounded-xl border border-red-200 bg-white p-4">
      <h3 className="mb-2 font-semibold text-red-700">Alertas: productos bajo mínimo</h3>
      {alertas.length === 0 ? (
        <p className="text-slate-500">Sin alertas: todos los productos están sobre su mínimo.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-red-50 text-red-800">
              <tr>
                <th className={th}>SKU</th>
                <th className={th}>Producto</th>
                <th className={th}>Stock total</th>
                <th className={th}>Mínimo</th>
                <th className={th}>Faltante</th>
              </tr>
            </thead>
            <tbody>
              {alertas.map((a) => (
                <tr key={a.producto.id} className="border-t border-red-100 text-red-700">
                  <td className={td}>{a.producto.sku}</td>
                  <td className={td}>{a.producto.nombre}</td>
                  <td className={td}>{num(a.stock_total)}</td>
                  <td className={td}>{num(a.stock_minimo)}</td>
                  <td className={`${td} font-bold`}>{num(a.faltante)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export function TablaMovimientos({ movimientos }: { movimientos: MovimientoReciente[] }) {
  return (
    <section aria-label="Últimos movimientos" className="rounded-xl border border-slate-200 bg-white p-4">
      <h3 className="mb-2 font-semibold">Últimos movimientos</h3>
      {movimientos.length === 0 ? (
        <p className="text-slate-500">Aún no hay movimientos registrados.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50">
              <tr>
                <th className={th}>Fecha</th>
                <th className={th}>Tipo</th>
                <th className={th}>Producto</th>
                <th className={th}>Cantidad</th>
                <th className={th}>Origen</th>
                <th className={th}>Destino</th>
                <th className={th}>Usuario</th>
              </tr>
            </thead>
            <tbody>
              {movimientos.map((m) => (
                <tr key={m.id} className="border-t border-slate-100">
                  <td className={td}>{fechaLocal(m.fecha)}</td>
                  <td className={td}>{m.tipo}</td>
                  <td className={td}>{m.producto.sku} · {m.producto.nombre}</td>
                  <td className={td}>{num(m.cantidad)}</td>
                  <td className={td}>{m.origen?.ruta ?? '—'}</td>
                  <td className={td}>{m.destino?.ruta ?? '—'}</td>
                  <td className={td}>{m.usuario.nombre}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
