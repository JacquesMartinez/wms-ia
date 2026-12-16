import { LogOut, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { NavLink } from 'react-router-dom'
import type { Usuario } from '../../api/tipos'
import { ETIQUETA_ROL } from '../../auth/permissions'
import { iniciales } from '../comun/iniciales'
import { Marca } from './Marca'
import { menuDe, type EntradaMenu } from './menu'

interface Props {
  usuario: Usuario | null
  /** Solo en escritorio: muestra únicamente los íconos. */
  contraida: boolean
  onContraer: () => void
  /** Solo en pantallas chicas: el menú es un cajón. */
  abierta: boolean
  onCerrar: () => void
  onSalir: () => void
}

const botonNoche = 'flex size-11 shrink-0 items-center justify-center rounded-control text-noche-texto transition-colors hover:bg-noche-alta hover:text-white'

function Enlace({ e, contraida, onIr }: { e: EntradaMenu; contraida: boolean; onIr: () => void }) {
  return (
    <NavLink
      to={e.ruta}
      end={e.ruta === '/'}
      onClick={onIr}
      title={contraida ? e.texto : undefined}
      className={({ isActive }) =>
        `relative flex min-h-12 items-center gap-3 rounded-control px-3.5 text-[0.9375rem] font-medium transition-colors lg:min-h-11 ${contraida ? 'lg:justify-center lg:px-0' : ''} ${
          isActive
            ? 'bg-noche-alta text-white before:absolute before:inset-y-2 before:left-0 before:w-1 before:rounded-full before:bg-viga'
            : 'text-noche-texto hover:bg-noche-alta/60 hover:text-white'
        }`
      }
    >
      <e.Icono aria-hidden="true" className="size-5 shrink-0" />
      <span className={contraida ? 'lg:sr-only' : ''}>{e.texto}</span>
    </NavLink>
  )
}

export function BarraLateral({ usuario, contraida, onContraer, abierta, onCerrar, onSalir }: Props) {
  const cerrar = useRef<HTMLButtonElement>(null)

  // Al abrir, `visibility` no se anima: el navegador no enfoca un elemento que todavía está oculto.
  useEffect(() => {
    if (!abierta) return
    cerrar.current?.focus()
    const alTeclear = (e: KeyboardEvent) => e.key === 'Escape' && onCerrar()
    window.addEventListener('keydown', alTeclear)
    return () => window.removeEventListener('keydown', alTeclear)
  }, [abierta, onCerrar])

  return (
    <>
      {abierta && <div aria-hidden="true" onClick={onCerrar} className="fixed inset-0 z-40 bg-noche/60 lg:hidden" />}
      <div
        id="menu-principal"
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col bg-noche duration-200 lg:visible lg:sticky lg:top-0 lg:h-dvh lg:translate-x-0 ${
          contraida ? 'lg:w-19' : 'lg:w-66'
        } ${abierta ? 'visible translate-x-0 transition-[translate,width]' : 'invisible -translate-x-full transition-[translate,visibility,width]'}`}
      >
        <div className={`flex h-18 shrink-0 items-center justify-between px-5 ${contraida ? 'lg:justify-center lg:px-0' : ''}`}>
          <h1><Marca conTexto={!contraida} /></h1>
          <button ref={cerrar} type="button" onClick={onCerrar} aria-label="Cerrar menú" className={`${botonNoche} lg:hidden`}>
            <X aria-hidden="true" className="size-5" />
          </button>
          {!contraida && (
            <button type="button" onClick={onContraer} aria-label="Contraer menú" title="Contraer menú" className={`${botonNoche} -mr-2 max-lg:hidden`}>
              <PanelLeftClose aria-hidden="true" className="size-5" />
            </button>
          )}
        </div>

        <nav aria-label="Principal" className={`min-h-0 flex-1 space-y-5 overflow-y-auto px-3 py-2 ${contraida ? 'lg:space-y-2' : ''} [scrollbar-width:thin] [scrollbar-color:var(--color-noche-alta)_transparent]`}>
          {menuDe(usuario?.rol).map((g) => (
            <div key={g.titulo} className={`space-y-1 ${contraida ? 'lg:border-t lg:border-noche-alta lg:pt-2 lg:first:border-t-0 lg:first:pt-0' : ''}`}>
              <p className={`px-3.5 pb-1 text-[0.8125rem] text-noche-texto/80 ${contraida ? 'lg:sr-only' : ''}`}>{g.titulo}</p>
              {g.entradas.map((e) => <Enlace key={e.ruta} e={e} contraida={contraida} onIr={onCerrar} />)}
            </div>
          ))}
        </nav>

        {usuario && (
          <div className={`flex shrink-0 items-center gap-3 border-t border-noche-alta p-4 ${contraida ? 'lg:flex-col lg:px-2' : ''}`}>
            {contraida && (
              <button type="button" onClick={onContraer} aria-label="Expandir menú" title="Expandir menú" className={`${botonNoche} max-lg:hidden`}>
                <PanelLeftOpen aria-hidden="true" className="size-5" />
              </button>
            )}
            <span aria-hidden="true" title={usuario.nombre} className="flex size-10 shrink-0 items-center justify-center rounded-full bg-marca-600 text-sm font-semibold text-white">
              {iniciales(usuario.nombre)}
            </span>
            <div role="group" aria-label="Sesión" className={`min-w-0 flex-1 leading-tight ${contraida ? 'lg:sr-only' : ''}`}>
              <p className="line-clamp-2 text-[0.9375rem] font-medium text-white">{usuario.nombre}</p>
              <p className="text-sm text-noche-texto">{ETIQUETA_ROL[usuario.rol]}</p>
            </div>
            <button type="button" onClick={onSalir} aria-label="Cerrar sesión" title="Cerrar sesión" className={botonNoche}>
              <LogOut aria-hidden="true" className="size-5" />
            </button>
          </div>
        )}
      </div>
    </>
  )
}
