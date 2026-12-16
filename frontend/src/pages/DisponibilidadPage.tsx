import { Box, PackageSearch, PackageX, Search } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { LIMITE_BUSQUEDA_STOCK, MIN_BUSQUEDA_STOCK, useBuscarStock, type StockProductoBuscado } from '../api/stock'
import { rutaVer3D } from '../almacen3d/niveles'
import { mensajeError } from '../components/comun/mensajes'
import { num } from '../components/dashboard/utils'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando, Vacio } from '../components/ui/Estados'
import { campo, enlaceSecundario, etiqueta, panel } from '../components/ui/estilos'
import { Medidor } from '../components/ui/Medidor'
import { useRetraso } from '../hooks/useRetraso'

/** Espera tras la última tecla antes de consultar. */
export const RETRASO_DISPONIBILIDAD_MS = 300

function Ubicaciones({ r }: { r: StockProductoBuscado }) {
  return (
    <table className="tabla">
      <caption className="sr-only">Ubicaciones de {r.producto.nombre}</caption>
      <thead>
        <tr>
          <th scope="col">Ubicación</th>
          <th scope="col" className="w-2/5 max-sm:hidden">Parte del total</th>
          <th scope="col" className="num">Cantidad</th>
        </tr>
      </thead>
      <tbody>
        {r.ubicaciones.map((u) => (
          <tr key={u.nivel_id}>
            <td>{u.ruta}</td>
            <td className="max-sm:hidden"><Medidor pct={r.total > 0 ? (u.cantidad / r.total) * 100 : 0} /></td>
            <td className="num text-lg font-semibold">{num(u.cantidad)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function TarjetaProducto({ r }: { r: StockProductoBuscado }) {
  const nivelIds = r.ubicaciones.map((u) => u.nivel_id)
  return (
    <li className={`${panel} overflow-hidden`}>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3 p-5">
        <p className="min-w-0 flex-1 basis-60 text-lg font-semibold text-balance">
          {r.producto.sku} · {r.producto.nombre}
        </p>
        {r.sin_stock ? (
          <p className="rounded-full bg-slate-100 px-3 py-1 text-sm font-medium text-slate-700">Sin stock</p>
        ) : (
          <>
            <p className="flex items-baseline gap-2 text-tinta-suave">
              Total: <strong className="text-3xl font-semibold tracking-tight text-tinta">{num(r.total)}</strong>
            </p>
            <Link to={rutaVer3D(nivelIds)} className={enlaceSecundario}>
              <Box aria-hidden="true" className="size-5" />
              Ver en 3D
            </Link>
          </>
        )}
      </div>
      {!r.sin_stock && <div className="border-t border-linea"><Ubicaciones r={r} /></div>}
    </li>
  )
}

/** Disponibilidad (AC-23, AC-29): los cuatro roles, solo lectura. */
export function DisponibilidadPage() {
  const [texto, setTexto] = useState('')
  const [consulta, adelantar] = useRetraso(texto.trim(), RETRASO_DISPONIBILIDAD_MS)
  const termino = texto.trim()
  const busqueda = useBuscarStock(consulta)
  const corto = termino.length > 0 && termino.length < MIN_BUSQUEDA_STOCK
  // isSuccess también es true con los datos provisionales de la búsqueda anterior: esos no son de este término.
  const resultados = consulta === termino && busqueda.isSuccess && !busqueda.isPlaceholderData ? busqueda.data : null

  function enviar(e: FormEvent) {
    e.preventDefault()
    adelantar(termino)
  }

  return (
    <section className="space-y-6">
      <EncabezadoPagina titulo="Disponibilidad" descripcion="Cuánto hay de un producto y en qué ubicación está." />
      <form onSubmit={enviar} role="search" className="max-w-3xl">
        <label htmlFor="disp-q" className={etiqueta}>
          Buscar producto por SKU o nombre
        </label>
        <div className="relative">
          <Search aria-hidden="true" className="pointer-events-none absolute bottom-4 left-4 size-6 text-tinta-tenue" />
          <input
            id="disp-q"
            type="search"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            autoComplete="off"
            autoFocus
            placeholder="Ej.: AUT-001 o filtro de aceite"
            className={`${campo} min-h-14 pl-13 text-lg`}
          />
        </div>
      </form>

      {termino.length === 0 && <Vacio Icono={PackageSearch}>Escribe al menos {MIN_BUSQUEDA_STOCK} letras del SKU o del nombre para ver cuánto hay y dónde está.</Vacio>}
      {corto && <p className="text-tinta-suave">Escribe al menos {MIN_BUSQUEDA_STOCK} caracteres.</p>}
      {!corto && termino.length > 0 && busqueda.isFetching && <Cargando>Buscando…</Cargando>}
      {busqueda.isError && !corto && <Aviso tono="error" rol="alert">{mensajeError(busqueda.error)}</Aviso>}
      {!corto && resultados && resultados.length === 0 && <Vacio Icono={PackageX}>No hay productos que coincidan con “{termino}”.</Vacio>}
      {!corto && resultados && resultados.length > 0 && (
        <ul className="space-y-4" aria-label="Resultados de disponibilidad">
          {resultados.map((r) => (
            <TarjetaProducto key={r.producto.id} r={r} />
          ))}
        </ul>
      )}
      {!corto && resultados?.length === LIMITE_BUSQUEDA_STOCK && (
        <p className="text-tinta-suave">Se muestran los primeros {LIMITE_BUSQUEDA_STOCK} productos. Escribe más letras o el SKU para acotar.</p>
      )}
    </section>
  )
}
