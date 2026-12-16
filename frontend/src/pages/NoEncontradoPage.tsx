import { MapPinOff } from 'lucide-react'
import { Link } from 'react-router-dom'
import { enlacePrimario } from '../components/ui/estilos'

export function NoEncontradoPage() {
  return (
    <div className="flex flex-col items-center gap-4 py-20 text-center">
      <span className="flex size-14 items-center justify-center rounded-full bg-marca-50 text-marca-600">
        <MapPinOff aria-hidden="true" className="size-7" />
      </span>
      <p className="text-lg text-tinta-suave">La página no existe.</p>
      <Link to="/" className={enlacePrimario}>Volver al inicio</Link>
    </div>
  )
}
