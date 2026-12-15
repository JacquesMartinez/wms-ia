import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { login as loginApi, obtenerYo } from '../api/auth'
import { CLAVE_TOKEN, CLAVE_USUARIO, EVENTO_SESION_EXPIRADA } from '../api/cliente'
import type { Usuario } from '../api/tipos'
import { AuthContext, type AuthValor } from './contexto'

function leerUsuario(): Usuario | null {
  const crudo = localStorage.getItem(CLAVE_USUARIO)
  if (!crudo || !localStorage.getItem(CLAVE_TOKEN)) return null
  try {
    return JSON.parse(crudo) as Usuario
  } catch {
    return null
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(leerUsuario)
  const qc = useQueryClient()

  const logout = useCallback(() => {
    localStorage.removeItem(CLAVE_TOKEN)
    localStorage.removeItem(CLAVE_USUARIO)
    setUsuario(null)
    qc.clear()
  }, [qc])

  const login = useCallback(async (username: string, password: string) => {
    const r = await loginApi(username.trim().toLowerCase(), password)
    localStorage.setItem(CLAVE_TOKEN, r.access_token)
    localStorage.setItem(CLAVE_USUARIO, JSON.stringify(r.usuario))
    setUsuario(r.usuario)
  }, [])

  const guardar = useCallback((yo: Usuario) => {
    localStorage.setItem(CLAVE_USUARIO, JSON.stringify(yo))
    setUsuario(yo)
  }, [])

  const refrescar = useCallback(async () => {
    try {
      guardar(await obtenerYo())
    } catch {
      // 401: el cliente ya emitió el evento que cierra la sesión; otros errores se ignoran.
    }
  }, [guardar])

  useEffect(() => {
    if (leerUsuario()) void obtenerYo().then(guardar, () => undefined)
    // Solo al montar con sesión guardada (login ya trae el usuario fresco).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    window.addEventListener(EVENTO_SESION_EXPIRADA, logout)
    return () => window.removeEventListener(EVENTO_SESION_EXPIRADA, logout)
  }, [logout])

  const valor = useMemo<AuthValor>(() => ({ usuario, login, logout, refrescar }), [usuario, login, logout, refrescar])
  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>
}
