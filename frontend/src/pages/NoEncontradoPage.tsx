import { Link } from 'react-router-dom'

export function NoEncontradoPage() {
  return (
    <div className="space-y-2">
      <p className="text-slate-600">La página no existe.</p>
      <Link to="/" className="text-blue-600 underline">
        Volver al inicio
      </Link>
    </div>
  )
}
