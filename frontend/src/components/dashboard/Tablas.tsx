import { ArrowLeftRight, CircleCheck } from 'lucide-react'
import type { Alerta, MovimientoReciente } from '../../api/dashboard'
import { fechaLegible } from '../historial/utils'
import { codigo, panel, tituloPanel } from '../ui/estilos'
import { Vacio } from '../ui/Estados'
import { Medidor } from '../ui/Medidor'
import { InsigniaTipo, Recorrido } from '../ui/Movimiento'
import { num } from './utils'

export function TablaAlertas({ alertas }: { alertas: Alerta[] }) {
  return (
    <section aria-label="Alertas de stock mínimo" className={`${panel} overflow-hidden`}>
      <div className="px-5 pt-5 pb-2">
        <h3 className={tituloPanel}>Productos bajo mínimo</h3>
        {alertas.length > 0 && <p className="text-sm text-tinta-tenue">La barra compara el stock con su mínimo.</p>}
      </div>
      {alertas.length === 0 ? (
        <Vacio Icono={CircleCheck} compacto>Sin alertas: todos los productos están sobre su mínimo.</Vacio>
      ) : (
        <div className="overflow-x-auto">
          <table className="tabla">
            <thead>
              <tr>
                <th scope="col">Producto</th>
                <th scope="col" className="num">Stock total</th>
                <th scope="col" className="num">Mínimo</th>
                <th scope="col" className="num">Faltante</th>
              </tr>
            </thead>
            <tbody>
              {alertas.map((a) => (
                <tr key={a.producto.id}>
                  <td>
                    <p className="font-medium">{a.producto.nombre}</p>
                    <p className={codigo}>{a.producto.sku}</p>
                  </td>
                  <td className="num w-24 sm:w-32">
                    <p className="mb-1.5">{num(a.stock_total)}</p>
                    <Medidor pct={a.stock_minimo > 0 ? (a.stock_total / a.stock_minimo) * 100 : 0} color="rojo" />
                  </td>
                  <td className="num text-tinta-suave">{num(a.stock_minimo)}</td>
                  <td className="num font-semibold text-red-700">{num(a.faltante)}</td>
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
    <section aria-label="Últimos movimientos" className={`${panel} overflow-hidden`}>
      <h3 className={`${tituloPanel} px-5 pt-5 pb-2`}>Últimos movimientos</h3>
      {movimientos.length === 0 ? (
        <Vacio Icono={ArrowLeftRight} compacto>Aún no hay movimientos registrados.</Vacio>
      ) : (
        <div className="overflow-x-auto">
          <table className="tabla tabla-fichas">
            <thead>
              <tr>
                <th scope="col">Tipo</th>
                <th scope="col">Producto</th>
                <th scope="col" className="num">Cantidad</th>
                <th scope="col">Ubicación</th>
                <th scope="col">Registrado</th>
              </tr>
            </thead>
            <tbody>
              {movimientos.map((m) => (
                <tr key={m.id}>
                  <td data-celda="tipo"><InsigniaTipo tipo={m.tipo} /></td>
                  <td>
                    <p className="font-medium">{m.producto.nombre}</p>
                    <p className={codigo}>{m.producto.sku}</p>
                  </td>
                  <td data-celda="cantidad" className="num font-semibold">{num(m.cantidad)}</td>
                  <td data-celda="ubicacion"><Recorrido origen={m.origen} destino={m.destino} /></td>
                  <td data-celda="registrado">
                    <p className="whitespace-nowrap tabular-nums">{fechaLegible(m.fecha)}</p>
                    <p className="text-sm text-tinta-tenue">{m.usuario.nombre}</p>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
