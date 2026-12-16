import { useState, type FormEvent } from 'react'
import { useGuardarUbicacion, type Estante, type Nivel, type Pasillo, type Zona } from '../../api/ubicaciones'
import { diferencias } from '../comun/diferencias'
import { mensajeError } from '../comun/mensajes'
import { m3, num } from '../dashboard/utils'
import { Aviso } from '../ui/Aviso'
import { botonSecundario } from '../ui/estilos'
import { CampoNumero, CampoTexto, PieFormulario } from '../ui/Formulario'
import { Modal } from '../ui/Modal'
import { siguienteCodigo } from './utils'

const MAX_CODIGO = 10

export function FormZona({ zona, onCerrar }: { zona?: Zona; onCerrar: () => void }) {
  const guardar = useGuardarUbicacion('zonas')
  const [codigo, setCodigo] = useState(zona?.codigo ?? '')
  const [nombre, setNombre] = useState(zona?.nombre ?? '')
  const [descripcion, setDescripcion] = useState(zona?.descripcion ?? '')

  function enviar(e: FormEvent) {
    e.preventDefault()
    const datos = { codigo, nombre: nombre.trim(), descripcion: descripcion.trim() || null }
    guardar.mutate({ id: zona?.id, datos: zona ? diferencias<typeof datos>(zona, datos) : datos }, { onSuccess: onCerrar })
  }

  return (
    <Modal titulo={zona ? `Editar zona ${zona.codigo}` : 'Nueva zona'} onCerrar={guardar.isPending ? undefined : onCerrar}>
      <form onSubmit={enviar} className="space-y-4" aria-label="Formulario de zona">
        <CampoTexto etiqueta="Código" valor={codigo} onCambiar={setCodigo} max={MAX_CODIGO} ayuda="Corto, como aparece en los carteles: A, B, FRIO." />
        <CampoTexto etiqueta="Nombre" valor={nombre} onCambiar={setNombre} max={80} />
        <CampoTexto etiqueta="Descripción (opcional)" valor={descripcion} onCambiar={setDescripcion} max={500} requerido={false} />
        <PieFormulario error={guardar.isError ? mensajeError(guardar.error) : null} guardando={guardar.isPending} onCerrar={onCerrar} />
      </form>
    </Modal>
  )
}

export function FormPasillo({ zona, pasillo, onCerrar, onCreado }: { zona: Zona; pasillo?: Pasillo; onCerrar: () => void; onCreado: (id: number) => void }) {
  const guardar = useGuardarUbicacion('pasillos')
  const [codigo, setCodigo] = useState(pasillo?.codigo ?? siguienteCodigo(zona.pasillos.map((p) => p.codigo), 'P1'))
  const [ancho, setAncho] = useState(String(pasillo?.ancho_m ?? 3))

  function enviar(e: FormEvent) {
    e.preventDefault()
    const datos = { codigo, ancho_m: Number(ancho) }
    guardar.mutate(
      { id: pasillo?.id, datos: pasillo ? diferencias<typeof datos>(pasillo, datos) : { zona_id: zona.id, ...datos } },
      { onSuccess: (r) => { if (!pasillo) onCreado(r.id); onCerrar() } },
    )
  }

  return (
    <Modal titulo={pasillo ? `Editar pasillo ${pasillo.codigo}` : `Nuevo pasillo en la zona ${zona.codigo}`} onCerrar={guardar.isPending ? undefined : onCerrar}>
      <form onSubmit={enviar} className="space-y-4" aria-label="Formulario de pasillo">
        <div className="grid gap-4 sm:grid-cols-2">
          <CampoTexto etiqueta="Código" valor={codigo} onCambiar={setCodigo} max={MAX_CODIGO} />
          <CampoNumero etiqueta="Ancho para circular (m)" valor={ancho} onCambiar={setAncho} paso={0.01} />
        </div>
        <PieFormulario error={guardar.isError ? mensajeError(guardar.error) : null} guardando={guardar.isPending} onCerrar={onCerrar} />
      </form>
    </Modal>
  )
}

export function FormEstante({ pasillo, estante, onCerrar }: { pasillo: Pasillo; estante?: Estante; onCerrar: () => void }) {
  const guardar = useGuardarUbicacion('estantes')
  // Los estantes de un pasillo suelen ser iguales: el nuevo parte de las medidas del último.
  const base = estante ?? pasillo.estantes.at(-1)
  const [codigo, setCodigo] = useState(estante?.codigo ?? siguienteCodigo(pasillo.estantes.map((e) => e.codigo), 'E1'))
  const [largo, setLargo] = useState(String(base?.largo_m ?? ''))
  const [fondo, setFondo] = useState(String(base?.fondo_m ?? ''))
  const [alto, setAlto] = useState(String(base?.alto_m ?? ''))

  function enviar(e: FormEvent) {
    e.preventDefault()
    const datos = { codigo, largo_m: Number(largo), fondo_m: Number(fondo), alto_m: Number(alto) }
    guardar.mutate({ id: estante?.id, datos: estante ? diferencias<typeof datos>(estante, datos) : { pasillo_id: pasillo.id, ...datos } }, { onSuccess: onCerrar })
  }

  return (
    <Modal titulo={estante ? `Editar estante ${estante.codigo}` : `Nuevo estante en el pasillo ${pasillo.codigo}`} onCerrar={guardar.isPending ? undefined : onCerrar}>
      <form onSubmit={enviar} className="space-y-4" aria-label="Formulario de estante">
        <CampoTexto etiqueta="Código" valor={codigo} onCambiar={setCodigo} max={MAX_CODIGO} />
        <div className="grid gap-4 sm:grid-cols-3">
          <CampoNumero etiqueta="Largo (m)" valor={largo} onCambiar={setLargo} paso={0.01} />
          <CampoNumero etiqueta="Fondo (m)" valor={fondo} onCambiar={setFondo} paso={0.01} />
          <CampoNumero etiqueta="Alto (m)" valor={alto} onCambiar={setAlto} paso={0.01} />
        </div>
        <PieFormulario error={guardar.isError ? mensajeError(guardar.error) : null} guardando={guardar.isPending} onCerrar={onCerrar} />
      </form>
    </Modal>
  )
}

export function FormNivel({ estante, nivel, onCerrar }: { estante: Estante; nivel?: Nivel; onCerrar: () => void }) {
  const guardar = useGuardarUbicacion('niveles')
  const base = nivel ?? estante.niveles.at(-1)
  const [numero, setNumero] = useState(String(nivel?.numero ?? (base?.numero ?? 0) + 1))
  const [alto, setAlto] = useState(String(base?.alto_m ?? ''))
  const [capKg, setCapKg] = useState(String(base?.capacidad_kg ?? ''))
  const [capM3, setCapM3] = useState(String(base?.capacidad_m3 ?? ''))
  const [activo, setActivo] = useState(nivel?.activo ?? true)
  const [agregado, setAgregado] = useState<string | null>(null)
  const espacio = estante.largo_m * estante.fondo_m * Number(alto)

  function guardarNivel(seguir: boolean) {
    const medidas = { alto_m: Number(alto), capacidad_kg: Number(capKg), capacidad_m3: Number(capM3) }
    setAgregado(null)
    guardar.mutate(
      { id: nivel?.id, datos: nivel ? diferencias<typeof medidas & { activo: boolean }>(nivel, { ...medidas, activo }) : { estante_id: estante.id, numero: Number(numero), ...medidas } },
      {
        onSuccess: () => {
          if (!seguir) return onCerrar()
          setAgregado(`Nivel ${numero} agregado.`)
          setNumero(String(Number(numero) + 1))
        },
      },
    )
  }

  function enviar(e: FormEvent) {
    e.preventDefault()
    guardarNivel(false)
  }

  return (
    <Modal titulo={nivel ? `Editar nivel ${nivel.numero} del estante ${estante.codigo}` : `Nuevo nivel en el estante ${estante.codigo}`} onCerrar={guardar.isPending ? undefined : onCerrar}>
      <form onSubmit={enviar} className="space-y-5" aria-label="Formulario de nivel">
        <div className="grid gap-4 sm:grid-cols-2">
          {!nivel && <CampoNumero etiqueta="Número (1 es el de abajo)" valor={numero} onCambiar={setNumero} paso={1} max={32767} />}
          <CampoNumero etiqueta="Alto (m)" valor={alto} onCambiar={setAlto} paso={0.01} />
          <CampoNumero etiqueta="Peso máximo (kg)" valor={capKg} onCambiar={setCapKg} paso={0.01} />
          <CampoNumero etiqueta="Volumen máximo (m³)" valor={capM3} onCambiar={setCapM3} paso={0.001} />
        </div>
        <p className="text-sm text-tinta-tenue">
          El estante mide {num(estante.largo_m)} × {num(estante.fondo_m)} m.
          {espacio > 0 && ` Con ese alto, el nivel tiene ${m3(espacio)} de espacio.`} El sistema no deja guardar más de lo que indiques aquí.
        </p>
        {nivel && (
          <label className="flex min-h-12 items-center gap-3">
            <input type="checkbox" className="size-5 shrink-0 accent-marca-600" checked={activo} onChange={(e) => setActivo(e.target.checked)} />
            Nivel en uso (si lo quitas, no recibe mercancía)
          </label>
        )}
        {agregado && <Aviso tono="exito" rol="status">{agregado}</Aviso>}
        <PieFormulario
          error={guardar.isError ? mensajeError(guardar.error) : null}
          guardando={guardar.isPending}
          onCerrar={onCerrar}
          // Lo ya agregado no se deshace: "Cancelar" haría pensar que sí.
          textoCerrar={agregado ? 'Cerrar' : undefined}
          extra={!nivel && (
            // No es submit: Enter activa el primer submit del formulario y debe ser "Guardar".
            <button type="button" className={botonSecundario} disabled={guardar.isPending} onClick={(e) => e.currentTarget.form?.reportValidity() && guardarNivel(true)}>
              Guardar y agregar otro
            </button>
          )}
        />
      </form>
    </Modal>
  )
}
