import { useState } from 'react'
import { descargarReporte, guardarArchivo, type FormatoArchivo, type TipoReporte } from '../../api/reportes'
import { mensajeError } from '../comun/mensajes'
import { botonSecundario } from '../usuarios/estilos'

const FORMATOS: { formato: FormatoArchivo; etiqueta: string }[] = [
  { formato: 'csv', etiqueta: 'CSV' },
  { formato: 'xlsx', etiqueta: 'Excel' },
  { formato: 'pdf', etiqueta: 'PDF' },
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
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-3">
        {FORMATOS.map(({ formato, etiqueta }) => (
          <button key={formato} type="button" className={botonSecundario} disabled={enCurso !== null} onClick={() => void descargar(formato)}>
            {enCurso === formato ? 'Descargando…' : `Descargar ${etiqueta}`}
          </button>
        ))}
      </div>
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">{error}</p>}
      {aviso && <p role="status" className="text-green-800">{aviso}</p>}
    </div>
  )
}
