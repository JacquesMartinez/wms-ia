import { createContext, useContext } from 'react'
import type { Usuario } from '../api/tipos'

export interface AuthValor {
  usuario: Usuario | null
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  refrescar: () => Promise<void>
}

export const AuthContext = createContext<AuthValor | null>(null)

export function useAuth(): AuthValor {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth requiere AuthProvider')
  return ctx
}
