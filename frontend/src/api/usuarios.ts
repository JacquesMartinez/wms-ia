import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './cliente'
import type { Pagina, Rol, Usuario } from './tipos'

export interface FiltrosUsuarios {
  rol: Rol | ''
  activo: '' | 'true' | 'false'
  pagina: number
  tamano: number
}

export interface UsuarioNuevo {
  username: string
  nombre: string
  password: string
  rol: Rol
}

export interface UsuarioCambios {
  nombre?: string
  rol?: Rol
  activo?: boolean
}

export function useUsuarios(f: FiltrosUsuarios) {
  const q = new URLSearchParams({ pagina: String(f.pagina), tamano: String(f.tamano) })
  if (f.rol) q.set('rol', f.rol)
  if (f.activo) q.set('activo', f.activo)
  return useQuery({
    queryKey: ['usuarios', f],
    queryFn: () => apiFetch<Pagina<Usuario>>(`/usuarios?${q.toString()}`),
    placeholderData: keepPreviousData,
  })
}

export function useCrearUsuario() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (datos: UsuarioNuevo) =>
      apiFetch<Usuario>('/usuarios', { method: 'POST', body: JSON.stringify(datos) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['usuarios'] }),
  })
}

export function useActualizarUsuario() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, cambios }: { id: number; cambios: UsuarioCambios }) =>
      apiFetch<Usuario>(`/usuarios/${id}`, { method: 'PATCH', body: JSON.stringify(cambios) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['usuarios'] }),
  })
}
