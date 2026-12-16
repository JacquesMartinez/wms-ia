import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

const ENFOCABLES = 'a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled)'

interface Props {
  titulo: string
  rol?: 'dialog' | 'alertdialog'
  /** Nombre accesible cuando no basta con el título. */
  nombre?: string
  /** Escape. Sin esta función no se puede cerrar (p. ej. mientras se guarda). */
  onCerrar?: () => void
  children: ReactNode
}

/** Ventana modal: el foco entra al abrir, no sale con Tab y vuelve a donde estaba al cerrar. */
export function Modal({ titulo, rol = 'dialog', nombre, onCerrar, children }: Props) {
  const idTitulo = useId()
  const caja = useRef<HTMLDivElement>(null)
  // Al renderizar, no en el efecto: un autoFocus del contenido ya habría movido el foco.
  const [previo] = useState(() => document.activeElement)

  useEffect(() => {
    const desborde = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    if (!caja.current?.contains(document.activeElement)) caja.current?.querySelector<HTMLElement>(ENFOCABLES)?.focus()
    return () => {
      document.body.style.overflow = desborde
      if (previo instanceof HTMLElement) previo.focus()
    }
  }, [previo])

  // En el documento: al hacer clic en un texto o al cambiar el contenido, el foco sale de los controles.
  useEffect(() => {
    function alTeclear(e: KeyboardEvent) {
      if (e.key === 'Escape') onCerrar?.()
      if (e.key !== 'Tab') return
      const items = caja.current?.querySelectorAll<HTMLElement>(ENFOCABLES)
      if (!items?.length) return
      const [primero, ultimo] = [items[0], items[items.length - 1]]
      const actual = document.activeElement
      const suelto = actual === caja.current || !caja.current?.contains(actual)
      if (e.shiftKey && (suelto || actual === primero)) {
        e.preventDefault()
        ultimo.focus()
      } else if (!e.shiftKey && (suelto || actual === ultimo)) {
        e.preventDefault()
        primero.focus()
      }
    }
    document.addEventListener('keydown', alTeclear)
    return () => document.removeEventListener('keydown', alTeclear)
  }, [onCerrar])

  // En <body>: ni los márgenes ni el apilado de la pantalla que lo abre lo afectan.
  return createPortal(
    <div role="presentation" className="fixed inset-0 z-50 flex items-end justify-center bg-noche/60 p-3 backdrop-blur-[2px] sm:items-center sm:p-6">
      <div
        ref={caja}
        role={rol}
        aria-modal="true"
        aria-label={nombre}
        aria-labelledby={nombre ? undefined : idTitulo}
        className="max-h-full w-full max-w-xl animate-entrar space-y-5 overflow-y-auto rounded-panel bg-white p-5 shadow-flotante sm:p-6"
      >
        <h3 id={idTitulo} className="font-titulo text-xl font-bold tracking-tight [font-stretch:108%]">{titulo}</h3>
        {children}
      </div>
    </div>,
    document.body,
  )
}
