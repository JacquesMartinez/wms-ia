import type { ReactNode } from 'react'
import { Aviso } from './Aviso'
import { botonPrimario, botonSecundario, campo, etiqueta } from './estilos'

interface PropsTexto {
  etiqueta: string
  valor: string
  onCambiar: (v: string) => void
  max: number
  requerido?: boolean
  /** Valores ya usados que se ofrecen al escribir. */
  opciones?: string[]
  idOpciones?: string
  ayuda?: string
}

export function CampoTexto({ etiqueta: texto, valor, onCambiar, max, requerido = true, opciones, idOpciones, ayuda }: PropsTexto) {
  return (
    <div>
      <label className="block">
        <span className={etiqueta}>{texto}</span>
        <input className={campo} value={valor} onChange={(e) => onCambiar(e.target.value)} maxLength={max} required={requerido} list={opciones && idOpciones} autoComplete="off" />
      </label>
      {opciones && idOpciones && (
        <datalist id={idOpciones}>
          {opciones.map((o) => <option key={o} value={o} />)}
        </datalist>
      )}
      {ayuda && <p className="mt-1.5 text-sm text-tinta-tenue">{ayuda}</p>}
    </div>
  )
}

interface PropsNumero {
  etiqueta: string
  valor: string
  onCambiar: (v: string) => void
  /** Precisión que admite el backend: 0.01, 0.001… También es el mínimo, salvo que se indique otro. */
  paso: number
  min?: number
  max?: number
}

export function CampoNumero({ etiqueta: texto, valor, onCambiar, paso, min = paso, max }: PropsNumero) {
  return (
    <label className="block">
      <span className={etiqueta}>{texto}</span>
      <input type="number" inputMode="decimal" className={`${campo} tabular-nums`} value={valor} onChange={(e) => onCambiar(e.target.value)} step={paso} min={min} max={max} required />
    </label>
  )
}

/** Error del backend y botones: igual en todos los formularios dentro de un Modal. */
export function PieFormulario({ error, guardando, onCerrar, extra, textoCerrar = 'Cancelar' }: { error: string | null; guardando: boolean; onCerrar: () => void; extra?: ReactNode; textoCerrar?: string }) {
  return (
    <>
      {error && <Aviso tono="error" rol="alert">{error}</Aviso>}
      <div className="flex flex-wrap justify-end gap-3 pt-1">
        <button type="button" className={botonSecundario} onClick={onCerrar} disabled={guardando}>
          {textoCerrar}
        </button>
        {extra}
        <button type="submit" className={botonPrimario} disabled={guardando}>
          {guardando ? 'Guardando…' : 'Guardar'}
        </button>
      </div>
    </>
  )
}
