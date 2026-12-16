import { Pencil, Plus, Trash2 } from 'lucide-react'
import type { Zona } from '../../api/ubicaciones'
import { botonIcono, botonSecundario, panel } from '../ui/estilos'
import { contar, type Dialogo } from './utils'

interface Props {
  zonas: Zona[]
  pasilloId: number | null
  onElegir: (pasilloId: number) => void
  onAbrir: (d: Dialogo) => void
}

/** Zonas con sus pasillos; el pasillo elegido se ve en detalle al lado. */
export function ListaZonas({ zonas, pasilloId, onElegir, onAbrir }: Props) {
  return (
    <ul aria-label="Zonas" className="space-y-4">
      {zonas.map((z) => (
        <li key={z.id} className={`${panel} p-3`}>
          <div className="flex items-center gap-1 pl-2">
            <div className="min-w-0 flex-1">
              <h3 className="font-semibold">Zona {z.codigo}</h3>
              <p className="truncate text-sm text-tinta-suave" title={z.descripcion ?? undefined}>{z.nombre}</p>
            </div>
            <button type="button" className={botonIcono} aria-label={`Editar zona ${z.codigo}`} title="Editar" onClick={() => onAbrir({ tipo: 'zona', zona: z })}>
              <Pencil aria-hidden="true" className="size-4" />
            </button>
            <button
              type="button"
              className={botonIcono}
              aria-label={`Eliminar zona ${z.codigo}`}
              title="Eliminar"
              onClick={() => onAbrir({ tipo: 'eliminar', objetivo: { recurso: 'zonas', id: z.id, nombre: `la zona ${z.codigo}`, contiene: z.pasillos.length > 0 ? contar(z.pasillos.length, 'pasillo') : null } })}
            >
              <Trash2 aria-hidden="true" className="size-4" />
            </button>
          </div>
          <ul className="mt-2 space-y-1">
            {z.pasillos.map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  aria-pressed={p.id === pasilloId}
                  onClick={() => onElegir(p.id)}
                  className={`flex min-h-12 w-full items-center justify-between gap-3 rounded-control px-3 text-left transition-colors ${p.id === pasilloId ? 'bg-marca-100 font-medium text-marca-800' : 'hover:bg-lienzo'}`}
                >
                  Pasillo {p.codigo}
                  <span className={`text-sm ${p.id === pasilloId ? '' : 'text-tinta-tenue'}`}>{contar(p.estantes.length, 'estante')}</span>
                </button>
              </li>
            ))}
          </ul>
          <button type="button" className={`${botonSecundario} mt-2 w-full`} aria-label={`Agregar pasillo a la zona ${z.codigo}`} onClick={() => onAbrir({ tipo: 'pasillo', zona: z })}>
            <Plus aria-hidden="true" className="size-4" />
            Agregar pasillo
          </button>
        </li>
      ))}
    </ul>
  )
}
