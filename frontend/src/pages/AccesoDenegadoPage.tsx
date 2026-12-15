import { Link } from 'react-router-dom'

export function AccesoDenegadoPage() {
  return (
    <div role="alert" className="space-y-3">
      <h2 className="text-xl font-semibold">Acceso denegado</h2>
      <p className="text-slate-600">No tienes permiso para ver esta pantalla.</p>
      <Link to="/" className="inline-block rounded-lg bg-slate-800 px-5 py-3 text-white">
        Volver al inicio
      </Link>
    </div>
  )
}
