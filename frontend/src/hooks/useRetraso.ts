import { useEffect, useState } from 'react'

/**
 * Devuelve `valor` tras `ms` sin cambios (evita una petición por cada tecla) y un setter para
 * adelantarlo (Enter). Un valor vacío pasa de inmediato.
 */
export function useRetraso(valor: string, ms: number): [string, (v: string) => void] {
  const [retrasado, setRetrasado] = useState(valor)
  useEffect(() => {
    const t = setTimeout(() => setRetrasado(valor), ms)
    return () => clearTimeout(t)
  }, [valor, ms])
  return [valor === '' ? '' : retrasado, setRetrasado]
}
