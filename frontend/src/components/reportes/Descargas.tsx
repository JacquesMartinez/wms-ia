import { Download, FileSpreadsheet, FileText, LoaderCircle, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { descargarReporte, guardarArchivo, type FormatoArchivo, type TipoReporte } from '../../api/reportes'
import { mensajeError } from '../comun/mensajes'
import { Aviso } from '../ui/Aviso'
import { botonSecundario } from '../ui/estilos'

const FORMATOS: { formato: FormatoArchivo; etiqueta: string; Icono: LucideIcon }[] = [
  { formato: 'csv', etiqueta: 'CSV', Icono: Download },
  { formato: 'xlsx', etiqueta: 'Excel', Icono: FileSpreadsheet },
  { formato: 'pdf', etiqueta: 'PDF', Icono: FileText },
]

/** Descarga con el token (fetch + blob): un enlace directo no podría enviar Authorization. */
export function Descargas({ tipo }: { tipo: TipoReporte }) {
  const [enCurso, setEnCurso] = useState<FormatoArchivo | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)

  async function descargar(formato: FormatoArchivo) {
    setEnCurso(formato)
    setError(null)
    setAviso(null)
    try {
      const { blob, nombre } = await descargarReporte(tipo, formato)
      guardarArchivo(blob, nombre)
      setAviso(`Descargado: ${nombre}`)
    } catch (e) {
      setError(mensajeError(e))
    } finally {
      setEnCurso(null)
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        {FORMATOS.map(({ formato, etiqueta, Icono }) => (
          <button key={formato} type="button" className={botonSecundario} disabled={enCurso !== null} onClick={() => void descargar(formato)}>
            {enCurso === formato ? <LoaderCircle aria-hidden="true" className="size-5 animate-spin" /> : <Icono aria-hidden="true" className="size-5" />}
            {enCurso === formato ? 'Descargando…' : `Descargar ${etiqueta}`}
          </button>
        ))}
      </div>
      {error && <Aviso tono="error" rol="alert">{error}</Aviso>}
      {aviso && <Aviso tono="exito" rol="status">{aviso}</Aviso>}
    </div>
  )
}
