import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { useApp } from '@/lib/contexto'
import { fecha } from '@/lib/formato'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Seccion } from './ConfigBatches'

type Rol = 'operador' | 'supervisor' | 'admin'
type UsuarioAdmin = { id: number; usuario: string; nombre: string; rol: Rol; activo: boolean; creado: string }
const ROLES: Record<Rol, string> = { operador: 'Operador', supervisor: 'Supervisor', admin: 'Administrador' }

function SelectorRol({ valor, cambiar, id }: { valor: Rol; cambiar: (r: Rol) => void; id?: string }) {
  return (
    <Select value={valor} onValueChange={(v) => cambiar(v as Rol)}>
      <SelectTrigger id={id} className="h-8 w-40" aria-label="Rol">
        <SelectValue>{ROLES[valor]}</SelectValue>
      </SelectTrigger>
      <SelectContent>
        {(Object.keys(ROLES) as Rol[]).map((r) => (
          <SelectItem key={r} value={r}>
            {ROLES[r]}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

function Nuevo() {
  const qc = useQueryClient()
  const [abierto, setAbierto] = useState(false)
  const [d, setD] = useState({ usuario: '', nombre: '', rol: 'operador' as Rol, clave: '' })
  const crear = useMutation({
    mutationFn: () => api('/api/admin/usuarios', { method: 'POST', json: d }),
    onSuccess: () => {
      toast.success(`Usuario ${d.usuario} creado`)
      setAbierto(false)
      setD({ usuario: '', nombre: '', rol: 'operador', clave: '' })
      qc.invalidateQueries({ queryKey: ['admin-usuarios'] })
    },
    onError: (e) => toast.error(e.message),
  })
  return (
    <Dialog open={abierto} onOpenChange={setAbierto}>
      <DialogTrigger render={<Button />}>Crear usuario</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Crear usuario</DialogTitle>
        </DialogHeader>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault()
            crear.mutate()
          }}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="u-usuario">Usuario</Label>
              <Input id="u-usuario" value={d.usuario} onChange={(e) => setD({ ...d, usuario: e.target.value })} required minLength={3} pattern="[a-zA-Z0-9._-]+" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="u-nombre">Nombre</Label>
              <Input id="u-nombre" value={d.nombre} onChange={(e) => setD({ ...d, nombre: e.target.value })} required />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="u-rol">Rol</Label>
              <SelectorRol id="u-rol" valor={d.rol} cambiar={(rol) => setD({ ...d, rol })} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="u-clave">Contraseña</Label>
              <Input id="u-clave" type="password" autoComplete="new-password" value={d.clave} onChange={(e) => setD({ ...d, clave: e.target.value })} required minLength={8} />
            </div>
          </div>
          <p className="text-sm text-tinta-2">Solo el administrador entra a Configuración. Operador y supervisor ven En vivo e Histórico.</p>
          <DialogFooter>
            <Button type="submit" disabled={crear.isPending}>
              Crear usuario
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function CambiarClave({ u, guardar }: { u: UsuarioAdmin; guardar: (clave: string) => void }) {
  const [abierto, setAbierto] = useState(false)
  const [clave, setClave] = useState('')
  return (
    <Dialog open={abierto} onOpenChange={(v) => { setAbierto(v); setClave('') }}>
      <DialogTrigger render={<Button variant="ghost" size="sm" />}>Cambiar contraseña</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Nueva contraseña para {u.nombre}</DialogTitle>
        </DialogHeader>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault()
            guardar(clave)
            setAbierto(false)
          }}
        >
          <div className="space-y-1.5">
            <Label htmlFor={`clave-${u.id}`}>Contraseña (mínimo 8 caracteres)</Label>
            <Input id={`clave-${u.id}`} type="password" autoComplete="new-password" value={clave} onChange={(e) => setClave(e.target.value)} minLength={8} required />
          </div>
          <DialogFooter>
            <Button type="submit">Cambiar contraseña</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function ConfigUsuarios() {
  const qc = useQueryClient()
  const { usuario: yo } = useApp()
  const lista = useQuery({ queryKey: ['admin-usuarios'], queryFn: () => api<UsuarioAdmin[]>('/api/admin/usuarios') })
  const editar = useMutation({
    mutationFn: ({ id, ...cambios }: { id: number; rol?: Rol; activo?: boolean; clave?: string }) =>
      api(`/api/admin/usuarios/${id}`, { method: 'PATCH', json: cambios }),
    onSuccess: () => {
      toast.success('Usuario actualizado')
      qc.invalidateQueries({ queryKey: ['admin-usuarios'] })
    },
    onError: (e) => toast.error(e.message),
  })
  return (
    <Seccion titulo="Usuarios" texto="Quién puede ingresar y qué puede hacer.">
      <div className="mb-3 flex justify-end">
        <Nuevo />
      </div>
      <table className="w-full text-sm">
        <thead className="text-left text-tinta-2">
          <tr className="border-b border-filete">
            <th className="py-2 pr-3 font-medium">Usuario</th>
            <th className="py-2 pr-3 font-medium">Rol</th>
            <th className="py-2 pr-3 font-medium">Creado</th>
            <th className="py-2 pr-3 font-medium">Activo</th>
            <th className="py-2 font-medium" />
          </tr>
        </thead>
        <tbody className="divide-y divide-filete">
          {lista.data?.map((u) => (
            <tr key={u.id}>
              <td className="py-2 pr-3">
                <div className="font-medium">{u.nombre}</div>
                <div className="text-tinta-2">{u.usuario}</div>
              </td>
              <td className="py-2 pr-3">
                <SelectorRol valor={u.rol} cambiar={(rol) => editar.mutate({ id: u.id, rol })} />
              </td>
              <td className="py-2 pr-3 text-tinta-2">{fecha(u.creado)}</td>
              <td className="py-2 pr-3">
                <Switch checked={u.activo} disabled={u.id === yo?.id} onCheckedChange={(activo) => editar.mutate({ id: u.id, activo })} aria-label={`Usuario ${u.usuario} activo`} />
              </td>
              <td className="py-2 text-right">
                <CambiarClave u={u} guardar={(clave) => editar.mutate({ id: u.id, clave })} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Seccion>
  )
}
