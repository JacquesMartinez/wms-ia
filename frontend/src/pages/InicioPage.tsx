import { useSalud } from '../hooks/useSalud'

export function InicioPage() {
  const { data, isPending, isError } = useSalud()

  let estado = 'API: cargando...'
  if (isError) estado = 'API: error de conexión'
  else if (data) estado = `API: ${data.status}`

  return (
    <div className="space-y-2">
      <p className="text-slate-600">Bienvenido al sistema de gestión de almacén.</p>
      <p role="status" className={isError ? 'text-red-600' : 'text-slate-500'} aria-busy={isPending}>
        {estado}
      </p>
    </div>
  )
}
