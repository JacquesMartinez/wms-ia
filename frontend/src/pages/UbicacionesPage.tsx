import { Pencil, Plus, Rows3, Warehouse } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useSincronizacion } from '../api/layout'
import { useAlmacen, useArbol, type Zona } from '../api/ubicaciones'
import { mensajeError } from '../components/comun/mensajes'
import { num } from '../components/dashboard/utils'
import { Aviso } from '../components/ui/Aviso'
import { EncabezadoPagina } from '../components/ui/EncabezadoPagina'
import { Cargando, Vacio } from '../components/ui/Estados'
import { botonPrimario, botonSecundario, enlaceSecundario, panel } from '../components/ui/estilos'
import { ConfirmarEliminar } from '../components/ubicaciones/ConfirmarEliminar'
import { DetallePasillo } from '../components/ubicaciones/DetallePasillo'
import { FormAlmacen } from '../components/ubicaciones/FormAlmacen'
import { FormEstante, FormNivel, FormPasillo, FormZona } from '../components/ubicaciones/FormsEstructura'
import { ListaZonas } from '../components/ubicaciones/ListaZonas'
import type { Dialogo } from '../components/ubicaciones/utils'

/** Punto `lg` de Tailwind: desde aquí la lista y el detalle van lado a lado. */
const ANCHO_DOS_COLUMNAS = 1024

/** El pasillo elegido o, si no hay o ya no existe, el primero. */
function ubicar(zonas: Zona[], id: number | null) {
  const todos = zonas.flatMap((zona) => zona.pasillos.map((pasillo) => ({ zona, pasillo })))
  return todos.find((x) => x.pasillo.id === id) ?? todos.at(0) ?? null
}

function DatosAlmacen({ onEditar }: { onEditar: () => void }) {
  const { data: a, isPending, isError, error } = useAlmacen()
  if (isPending) return <Cargando>Cargando los datos del almacén…</Cargando>
  if (isError) return <Aviso tono="error" rol="alert">{mensajeError(error)}</Aviso>
  return (
    <section aria-label="Datos del almacén" className={`${panel} flex flex-wrap items-center gap-x-5 gap-y-3 p-5`}>
      <Warehouse aria-hidden="true" className="size-6 shrink-0 text-marca-600 max-sm:hidden" />
      <div className="min-w-0 flex-1 basis-60">
        <h3 className="font-semibold">{a?.nombre ?? 'Almacén sin configurar'}</h3>
        <p className="text-tinta-suave tabular-nums">
          {a
            ? `${num(a.largo_m)} m de largo, ${num(a.ancho_m)} m de ancho y ${num(a.alto_m)} m de alto. Entrada a ${num(a.entrada.x)} m a lo largo y ${num(a.entrada.z)} m a lo ancho.`
            : 'Indica sus medidas y dónde está la entrada.'}
        </p>
      </div>
      <button type="button" className={botonSecundario} onClick={onEditar}>
        <Pencil aria-hidden="true" className="size-4" />
        Editar datos
      </button>
    </section>
  )
}

/** Estructura del almacén (HU-02; AC-09, AC-10, AC-59): solo el admin. */
export function UbicacionesPage() {
  const arbol = useArbol()
  const almacen = useAlmacen()
  const sync = useSincronizacion()
  const [pasilloId, setPasilloId] = useState<number | null>(null)
  const [dialogo, setDialogo] = useState<Dialogo | null>(null)
  const detalle = useRef<HTMLDivElement>(null)
  const cerrar = () => setDialogo(null)
  const zonas = arbol.data
  const actual = zonas ? ubicar(zonas, pasilloId) : null
  const hayNiveles = zonas?.some((z) => z.pasillos.some((p) => p.estantes.some((e) => e.niveles.length > 0)))

  function elegir(id: number) {
    setPasilloId(id)
    // En una sola columna el detalle queda debajo de la lista: sin esto, tocar un pasillo parece no hacer nada.
    if (window.innerWidth < ANCHO_DOS_COLUMNAS) detalle.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <section className="space-y-6">
      <EncabezadoPagina
        titulo="Ubicaciones"
        descripcion="Dónde se guarda la mercancía: zona › pasillo › estante › nivel."
        acciones={(
          <button type="button" className={botonPrimario} onClick={() => setDialogo({ tipo: 'zona' })}>
            <Plus aria-hidden="true" className="size-5" />
            Nueva zona
          </button>
        )}
      />

      {sync.data?.desactualizado && hayNiveles && (
        <Aviso tono="alerta" rol="status" accion={<Link to="/almacen/revision" className={enlaceSecundario}>Revisar modelo 3D</Link>}>
          {sync.data.publicado
            ? 'La estructura cambió y el Almacén 3D todavía muestra la anterior. Genera y publica un modelo nuevo.'
            : sync.data.mensaje}
        </Aviso>
      )}

      <DatosAlmacen onEditar={() => setDialogo({ tipo: 'almacen' })} />

      {arbol.isPending && <Cargando>Cargando ubicaciones…</Cargando>}
      {arbol.isError && <Aviso tono="error" rol="alert">{mensajeError(arbol.error)}</Aviso>}
      {zonas && zonas.length === 0 && <Vacio Icono={Rows3}>Aún no hay ubicaciones. Crea una zona y agrégale pasillos, estantes y niveles.</Vacio>}
      {zonas && zonas.length > 0 && (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[17rem_minmax(0,1fr)] lg:items-start xl:grid-cols-[20rem_minmax(0,1fr)]">
          <ListaZonas zonas={zonas} pasilloId={actual?.pasillo.id ?? null} onElegir={elegir} onAbrir={setDialogo} />
          <div ref={detalle} className="scroll-mt-20">
            {actual ? (
              <DetallePasillo zona={actual.zona} pasillo={actual.pasillo} onAbrir={setDialogo} />
            ) : (
              <Vacio Icono={Rows3}>Agrega un pasillo a una zona para empezar a colocar estantes.</Vacio>
            )}
          </div>
        </div>
      )}

      {dialogo?.tipo === 'almacen' && <FormAlmacen almacen={almacen.data ?? null} onCerrar={cerrar} />}
      {dialogo?.tipo === 'zona' && <FormZona zona={dialogo.zona} onCerrar={cerrar} />}
      {dialogo?.tipo === 'pasillo' && <FormPasillo zona={dialogo.zona} pasillo={dialogo.pasillo} onCerrar={cerrar} onCreado={setPasilloId} />}
      {dialogo?.tipo === 'estante' && <FormEstante pasillo={dialogo.pasillo} estante={dialogo.estante} onCerrar={cerrar} />}
      {dialogo?.tipo === 'nivel' && <FormNivel estante={dialogo.estante} nivel={dialogo.nivel} onCerrar={cerrar} />}
      {dialogo?.tipo === 'eliminar' && <ConfirmarEliminar objetivo={dialogo.objetivo} onCerrar={cerrar} />}
    </section>
  )
}
