import { apiFetch } from './cliente'
import type { Usuario } from './tipos'

export interface TokenOut {
  access_token: string
  token_type: 'bearer'
  expira_en: number
  usuario: Usuario
}

export function login(username: string, password: string): Promise<TokenOut> {
  return apiFetch<TokenOut>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export function obtenerYo(): Promise<Usuario> {
  return apiFetch<Usuario>('/auth/me')
}
