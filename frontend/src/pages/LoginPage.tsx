import { Eye, EyeOff, LoaderCircle } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ApiError } from '../api/cliente'
import { useAuth } from '../auth/contexto'
import { IlustracionRack } from '../components/nav/IlustracionRack'
import { Marca } from '../components/nav/Marca'
import { Aviso } from '../components/ui/Aviso'
import { botonPrimario, campo, etiqueta } from '../components/ui/estilos'

export function LoginPage() {
  const { usuario, login } = useAuth()
  const navigate = useNavigate()
  const ubicacion = useLocation()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  const destino = (ubicacion.state as { desde?: string } | null)?.desde ?? '/'
  if (usuario) return <Navigate to={destino} replace />

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setEnviando(true)
    try {
      await login(username, password)
      navigate(destino, { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No se pudo conectar con el servidor')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="grid min-h-dvh bg-white max-lg:grid-rows-[auto_1fr] lg:grid-cols-[1.1fr_1fr]">
      <div className="relative flex flex-col overflow-hidden bg-noche p-6 lg:p-12">
        <h1><Marca /></h1>
        <p className="mt-6 max-w-lg font-titulo text-2xl leading-tight font-bold tracking-tight text-balance text-white [font-stretch:112%] sm:text-3xl lg:mt-10 lg:text-5xl">
          <span className="lg:block">Qué hay,</span> <span className="lg:block">cuánto hay</span> <span className="lg:block">y dónde está.</span>
        </p>
        <div className="relative mt-10 min-h-0 flex-1 max-lg:hidden">
          <IlustracionRack className="absolute inset-x-0 top-0 -bottom-12 mx-auto h-[calc(100%+3rem)] w-full" />
        </div>
      </div>

      <div className="flex justify-center p-6 pt-10 lg:items-center lg:p-12">
        <form onSubmit={enviar} className="w-full max-w-sm space-y-5">
          <div className="space-y-1">
            <h2 className="font-titulo text-2xl font-bold tracking-tight [font-stretch:112%]">Inicia sesión</h2>
            <p className="text-tinta-suave">Usa la cuenta que te dio el administrador.</p>
          </div>
          <label className="block">
            <span className={etiqueta}>Usuario</span>
            <input
              className={campo}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              autoFocus
              required
            />
          </label>
          <div>
            <label htmlFor="password" className={etiqueta}>Contraseña</label>
            <div className="relative">
              <input
                id="password"
                type={visible ? 'text' : 'password'}
                className={`${campo} pr-14`}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                onClick={() => setVisible(!visible)}
                aria-label={visible ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                className="absolute right-0 bottom-0 flex size-12 items-center justify-center rounded-control text-tinta-tenue hover:text-tinta"
              >
                {visible ? <EyeOff aria-hidden="true" className="size-5" /> : <Eye aria-hidden="true" className="size-5" />}
              </button>
            </div>
          </div>
          {error && <Aviso tono="error" rol="alert">{error}</Aviso>}
          <button type="submit" disabled={enviando} className={`${botonPrimario} min-h-13 w-full text-base font-semibold`}>
            {enviando && <LoaderCircle aria-hidden="true" className="size-5 animate-spin" />}
            {enviando ? 'Ingresando...' : 'Ingresar'}
          </button>
        </form>
      </div>
    </div>
  )
}
