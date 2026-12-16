import { Menu } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Outlet } from 'react-router-dom'
import { useAuth } from '../auth/contexto'
import { BarraLateral } from './nav/BarraLateral'
import { Marca } from './nav/Marca'

const CLAVE_MENU = 'wms_menu'
const ANCHO_COMODO = 1280
/** Punto `lg` de Tailwind: desde aquí el menú es fijo, no un cajón. */
const ANCHO_MENU_FIJO = 1024

/** Se recuerda lo que eligió la persona; sin elección, se contrae si la pantalla es angosta. */
function contraidaAlInicio(): boolean {
  const guardado = localStorage.getItem(CLAVE_MENU)
  return guardado ? guardado === 'contraido' : window.innerWidth < ANCHO_COMODO
}

export function Layout() {
  const { usuario, logout } = useAuth()
  const [contraida, setContraida] = useState(contraidaAlInicio)
  const [abierta, setAbierta] = useState(false)
  const botonMenu = useRef<HTMLButtonElement>(null)

  const alternar = () => {
    localStorage.setItem(CLAVE_MENU, contraida ? 'expandido' : 'contraido')
    setContraida(!contraida)
  }
  const cerrar = useCallback(() => setAbierta(false), [])

  // Con el cajón abierto el resto es `inert`: el foco vuelve al botón cuando deja de serlo.
  useEffect(() => {
    if (!abierta) return
    const boton = botonMenu.current
    const alRedimensionar = () => window.innerWidth >= ANCHO_MENU_FIJO && setAbierta(false)
    window.addEventListener('resize', alRedimensionar)
    return () => {
      window.removeEventListener('resize', alRedimensionar)
      boton?.focus()
    }
  }, [abierta])

  return (
    <div className="min-h-dvh lg:flex">
      <BarraLateral usuario={usuario} contraida={contraida} onContraer={alternar} abierta={abierta} onCerrar={cerrar} onSalir={logout} />
      <div className="min-w-0 flex-1" inert={abierta}>
        <div className="sticky top-0 z-30 flex h-16 items-center gap-3 bg-noche px-3 lg:hidden">
          <button
            ref={botonMenu}
            type="button"
            onClick={() => setAbierta(true)}
            aria-label="Abrir menú"
            aria-expanded={abierta}
            aria-controls="menu-principal"
            className="flex size-12 items-center justify-center rounded-control text-white hover:bg-noche-alta"
          >
            <Menu aria-hidden="true" className="size-6" />
          </button>
          <span aria-hidden="true"><Marca /></span>
        </div>
        <main className="mx-auto max-w-[90rem] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
