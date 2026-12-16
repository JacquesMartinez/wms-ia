import { Lock } from 'lucide-react'
import { Link } from 'react-router-dom'
import { enlacePrimario } from '../components/ui/estilos'

export function AccesoDenegadoPage() {
  return (
    <div role="alert" className="flex flex-col items-center gap-4 py-20 text-center">
      <span className="flex size-14 items-center justify-center rounded-full bg-marca-50 text-marca-600">
        <Lock aria-hidden="true" className="size-7" />
      </span>
      <div className="space-y-1">
        <h2 className="font-titulo text-2xl font-bold tracking-tight [font-stretch:112%]">Acceso denegado</h2>
        <p className="text-tinta-suave">No tienes permiso para ver esta pantalla.</p>
      </div>
      <Link to="/" className={enlacePrimario}>Volver al inicio</Link>
    </div>
  )
}
