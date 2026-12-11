import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useQueryClient } from '@tanstack/react-query'
import { api, ErrorApi, type Usuario } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

export function Ingresar() {
  const [usuario, setUsuario] = useState('')
  const [clave, setClave] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)
  const qc = useQueryClient()
  const navegar = useNavigate()
  const [params] = useSearchParams()

  async function enviar(e: React.FormEvent) {
    e.preventDefault()
    setEnviando(true)
    setError(null)
    try {
      const u = await api<Usuario>('/api/auth/ingresar', { method: 'POST', json: { usuario, clave } })
      qc.setQueryData(['sesion'], u)
      navegar(params.get('volver') ?? '/', { replace: true })
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : 'No se pudo iniciar sesión.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <main className="grid min-h-svh place-items-center bg-plano p-6">
      <form onSubmit={enviar} className="panel w-full max-w-sm p-7">
        <h1 className="ancho-max text-2xl font-bold tracking-tight">Conteo de trozado</h1>
        <p className="mt-1 mb-6 text-tinta-2">Ingresa para configurar líneas y batches.</p>
        <div className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="usuario">Usuario</Label>
            <Input id="usuario" autoComplete="username" autoFocus value={usuario} onChange={(e) => setUsuario(e.target.value)} required className="h-10" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="clave">Contraseña</Label>
            <Input id="clave" type="password" autoComplete="current-password" value={clave} onChange={(e) => setClave(e.target.value)} required className="h-10" />
          </div>
          {error && (
            <p role="alert" className="text-sm font-medium text-destructive">
              {error}
            </p>
          )}
          <Button type="submit" disabled={enviando} className="h-10 w-full text-[0.95rem]">
            {enviando ? 'Ingresando…' : 'Ingresar'}
          </Button>
          <Button type="button" variant="ghost" className="h-9 w-full text-tinta-2" onClick={() => navegar('/')}>
            Volver a En vivo
          </Button>
        </div>
      </form>
    </main>
  )
}
