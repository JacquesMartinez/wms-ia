import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '../api/cliente'

export interface Salud {
  status: string
}

export function useSalud() {
  return useQuery({
    queryKey: ['salud'],
    queryFn: () => apiFetch<Salud>('/health'),
    retry: false,
  })
}
