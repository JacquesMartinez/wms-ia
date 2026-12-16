import { useState, type FormEvent } from 'react'
import { useGuardarAlmacen, type Almacen } from '../../api/ubicaciones'
import { mensajeError } from '../comun/mensajes'
import { CampoNumero, CampoTexto, PieFormulario } from '../ui/Formulario'
import { Modal } from '../ui/Modal'

export function FormAlmacen({ almacen, onCerrar }: { almacen: Almacen | null; onCerrar: () => void }) {
  const guardar = useGuardarAlmacen()
  const [nombre, setNombre] = useState(almacen?.nombre ?? '')
  const [largo, setLargo] = useState(String(almacen?.largo_m ?? ''))
  const [ancho, setAncho] = useState(String(almacen?.ancho_m ?? ''))
  const [alto, setAlto] = useState(String(almacen?.alto_m ?? ''))
  const [x, setX] = useState(String(almacen?.entrada.x ?? 0))
  const [z, setZ] = useState(String(almacen?.entrada.z ?? 0))

  function enviar(e: FormEvent) {
    e.preventDefault()
    guardar.mutate(
      { nombre: nombre.trim(), largo_m: Number(largo), ancho_m: Number(ancho), alto_m: Number(alto), entrada: { x: Number(x), z: Number(z) } },
      { onSuccess: onCerrar },
    )
  }

  return (
    <Modal titulo="Datos del almacén" onCerrar={guardar.isPending ? undefined : onCerrar}>
      <form onSubmit={enviar} className="space-y-5" aria-label="Formulario del almacén">
        <CampoTexto etiqueta="Nombre" valor={nombre} onCambiar={setNombre} max={100} />
        <div className="grid gap-4 sm:grid-cols-3">
          <CampoNumero etiqueta="Largo (m)" valor={largo} onCambiar={setLargo} paso={0.01} />
          <CampoNumero etiqueta="Ancho (m)" valor={ancho} onCambiar={setAncho} paso={0.01} />
          <CampoNumero etiqueta="Alto (m)" valor={alto} onCambiar={setAlto} paso={0.01} />
        </div>
        <fieldset>
          <legend className="font-semibold">Dónde está la entrada</legend>
          <p className="mt-1 mb-3 text-sm text-tinta-tenue">Distancia desde la misma esquina del almacén. De ahí parten las rutas del 3D.</p>
          <div className="grid gap-4 sm:grid-cols-2">
            <CampoNumero etiqueta="A lo largo (m)" valor={x} onCambiar={setX} paso={0.01} min={0} max={Number(largo) || undefined} />
            <CampoNumero etiqueta="A lo ancho (m)" valor={z} onCambiar={setZ} paso={0.01} min={0} max={Number(ancho) || undefined} />
          </div>
        </fieldset>
        <PieFormulario error={guardar.isError ? mensajeError(guardar.error) : null} guardando={guardar.isPending} onCerrar={onCerrar} />
      </form>
    </Modal>
  )
}
