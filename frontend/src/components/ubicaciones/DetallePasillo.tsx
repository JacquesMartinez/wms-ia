import { Pencil, Plus, Rows3, Trash2 } from 'lucide-react'
import type { Estante, Nivel, Pasillo, Zona } from '../../api/ubicaciones'
import { kg, m3, num, pct1 } from '../dashboard/utils'
import { Vacio } from '../ui/Estados'
import { botonIcono, botonPrimario, botonSecundario, panel } from '../ui/estilos'
import { Medidor } from '../ui/Medidor'
import { contar, type Dialogo } from './utils'

type Abrir = (d: Dialogo) => void

function FilaNivel({ n, estante, onAbrir }: { n: Nivel; estante: Estante; onAbrir: Abrir }) {
  const nombre = `nivel ${n.numero} del estante ${estante.codigo}`
  return (
    <tr>
      <th scope="row" className="border-b-0! text-[0.9375rem]! text-tinta!">
        Nivel {n.numero}
        {!n.activo && <span className="ml-2 rounded-full bg-slate-100 px-2.5 py-0.5 text-sm font-medium text-slate-700">Sin uso</span>}
      </th>
      <td className="num whitespace-nowrap max-md:hidden">{num(n.alto_m)} m</td>
      <td className="num whitespace-nowrap">
        <p>{kg(n.capacidad_kg)}</p>
        <p className="text-tinta-suave">{num(n.capacidad_m3)} m³</p>
      </td>
      <td className="w-1/4 max-sm:hidden">
        <p className="mb-1 tabular-nums">{pct1(n.ocupacion_pct)}</p>
        <Medidor pct={n.ocupacion_pct} color={n.color} />
        <p className="sr-only">{kg(n.carga_kg)} y {m3(n.carga_m3)} en uso</p>
      </td>
      <td>
        <div className="flex justify-end">
          <button type="button" className={botonIcono} aria-label={`Editar ${nombre}`} title="Editar" onClick={() => onAbrir({ tipo: 'nivel', estante, nivel: n })}>
            <Pencil aria-hidden="true" className="size-4" />
          </button>
          <button type="button" className={botonIcono} aria-label={`Eliminar ${nombre}`} title="Eliminar" onClick={() => onAbrir({ tipo: 'eliminar', objetivo: { recurso: 'niveles', id: n.id, nombre: `el ${nombre}`, contiene: null } })}>
            <Trash2 aria-hidden="true" className="size-4" />
          </button>
        </div>
      </td>
    </tr>
  )
}

function TarjetaEstante({ e, pasillo, onAbrir }: { e: Estante; pasillo: Pasillo; onAbrir: Abrir }) {
  return (
    <li className={`${panel} overflow-hidden`}>
      <div className="flex flex-wrap items-center gap-x-1 gap-y-2 py-3 pr-3 pl-5">
        <div className="min-w-0 flex-1 basis-48">
          <h4 className="font-semibold">Estante {e.codigo}</h4>
          <p className="text-sm text-tinta-suave tabular-nums">{num(e.largo_m)} m de largo, {num(e.fondo_m)} m de fondo, {num(e.alto_m)} m de alto</p>
        </div>
        <button type="button" className={botonSecundario} aria-label={`Agregar nivel al estante ${e.codigo}`} onClick={() => onAbrir({ tipo: 'nivel', estante: e })}>
          <Plus aria-hidden="true" className="size-4" />
          Agregar nivel
        </button>
        <button type="button" className={botonIcono} aria-label={`Editar estante ${e.codigo}`} title="Editar" onClick={() => onAbrir({ tipo: 'estante', pasillo, estante: e })}>
          <Pencil aria-hidden="true" className="size-4" />
        </button>
        <button
          type="button"
          className={botonIcono}
          aria-label={`Eliminar estante ${e.codigo}`}
          title="Eliminar"
          onClick={() => onAbrir({ tipo: 'eliminar', objetivo: { recurso: 'estantes', id: e.id, nombre: `el estante ${e.codigo}`, contiene: e.niveles.length > 0 ? contar(e.niveles.length, 'nivel', 'niveles') : null } })}
        >
          <Trash2 aria-hidden="true" className="size-4" />
        </button>
      </div>
      <div className="overflow-x-auto border-t border-linea">
        {e.niveles.length === 0 ? (
          <p className="px-5 py-4 text-tinta-suave">Sin niveles todavía: agrega al menos uno para poder guardar mercancía aquí.</p>
        ) : (
          <table className="tabla">
            <caption className="sr-only">Niveles del estante {e.codigo}, del más alto al más bajo</caption>
            <thead>
              <tr>
                <th scope="col">Nivel</th>
                <th scope="col" className="num max-md:hidden">Alto</th>
                <th scope="col" className="num">Capacidad</th>
                <th scope="col" className="max-sm:hidden">Ocupación</th>
                <th scope="col" className="num">Acciones</th>
              </tr>
            </thead>
            {/* Como en el estante real: el nivel 1 queda abajo. */}
            <tbody>
              {e.niveles.toReversed().map((n) => <FilaNivel key={n.id} n={n} estante={e} onAbrir={onAbrir} />)}
            </tbody>
          </table>
        )}
      </div>
    </li>
  )
}

export function DetallePasillo({ zona, pasillo: p, onAbrir }: { zona: Zona; pasillo: Pasillo; onAbrir: Abrir }) {
  return (
    <section aria-label={`Pasillo ${p.codigo} de la zona ${zona.codigo}`} className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-1 gap-y-3">
        <div className="min-w-0 flex-1 basis-48">
          <h3 className="text-lg font-semibold">Zona {zona.codigo} › Pasillo {p.codigo}</h3>
          <p className="text-tinta-suave tabular-nums">{num(p.ancho_m)} m de ancho</p>
        </div>
        <div className="flex items-center gap-1">
          <button type="button" className={botonPrimario} onClick={() => onAbrir({ tipo: 'estante', pasillo: p })}>
            <Plus aria-hidden="true" className="size-5" />
            Agregar estante
          </button>
          <button type="button" className={botonIcono} aria-label={`Editar pasillo ${p.codigo}`} title="Editar" onClick={() => onAbrir({ tipo: 'pasillo', zona, pasillo: p })}>
            <Pencil aria-hidden="true" className="size-4" />
          </button>
          <button
            type="button"
            className={botonIcono}
            aria-label={`Eliminar pasillo ${p.codigo}`}
            title="Eliminar"
            onClick={() => onAbrir({ tipo: 'eliminar', objetivo: { recurso: 'pasillos', id: p.id, nombre: `el pasillo ${p.codigo}`, contiene: p.estantes.length > 0 ? contar(p.estantes.length, 'estante') : null } })}
          >
            <Trash2 aria-hidden="true" className="size-4" />
          </button>
        </div>
      </div>
      {p.estantes.length === 0 ? (
        <Vacio Icono={Rows3}>Este pasillo no tiene estantes. Agrega el primero y después sus niveles.</Vacio>
      ) : (
        <ul className="space-y-4" aria-label="Estantes">
          {p.estantes.map((e) => <TarjetaEstante key={e.id} e={e} pasillo={p} onAbrir={onAbrir} />)}
        </ul>
      )}
    </section>
  )
}
