import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { useApp } from '@/lib/contexto'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { Seccion } from './ConfigBatches'

type ClaseAdmin = {
  id: number
  codigo: string
  nombre: string
  indice_modelo: number
  color: string
  material_sap: string | null
  unidad_sap: string
  equivale_piezas: number
  activa: boolean
}
type Piezas = { piezas_por_pollo: number; clases: ClaseAdmin[] }

export function ConfigPiezas() {
  const qc = useQueryClient()
  const { color } = useApp()
  const remoto = useQuery({ queryKey: ['admin-piezas'], queryFn: () => api<Piezas>('/api/admin/piezas') })
  const [p, setP] = useState<Piezas | null>(null)
  useEffect(() => {
    if (remoto.data) setP(remoto.data)
  }, [remoto.data])
  const guardar = useMutation({
    mutationFn: (d: Piezas) =>
      api<Piezas>('/api/admin/piezas', {
        method: 'PUT',
        json: { piezas_por_pollo: d.piezas_por_pollo, clases: d.clases.map(({ codigo: _c, indice_modelo: _i, ...r }) => r) },
      }),
    onSuccess: (r) => {
      qc.setQueryData(['admin-piezas'], r)
      qc.invalidateQueries({ queryKey: ['historico'] })
      toast.success('Piezas guardadas')
    },
    onError: (e) => toast.error(e.message),
  })
  if (!p) return <p className="text-tinta-2">Cargando…</p>
  const cambiar = (id: number, c: Partial<ClaseAdmin>) => setP({ ...p, clases: p.clases.map((x) => (x.id === id ? { ...x, ...c } : x)) })
  const cambiado = JSON.stringify(p) !== JSON.stringify(remoto.data)

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        guardar.mutate(p)
      }}
    >
      <Seccion titulo="Piezas y materiales SAP" texto="El código de material de cada pieza va en el envío a SAP. Si falta, el envío sale con una advertencia.">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-tinta-2">
              <tr className="border-b border-filete">
                <th className="py-2 pr-3 font-medium">Pieza</th>
                <th className="py-2 pr-3 font-medium">Material SAP</th>
                <th className="py-2 pr-3 font-medium">Unidad</th>
                <th className="py-2 pr-3 font-medium">Equivale a</th>
                <th className="py-2 font-medium">Se cuenta</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-filete">
              {p.clases.map((c) => (
                <tr key={c.id}>
                  <td className="py-2 pr-3">
                    <div className="flex items-center gap-2">
                      <span className="h-7 w-1.5 shrink-0 rounded-full" style={{ background: color(c.color) }} aria-hidden />
                      <Input value={c.nombre} onChange={(e) => cambiar(c.id, { nombre: e.target.value })} aria-label="Nombre" className="h-8 w-44" />
                      <span className="text-xs text-tinta-3">clase {c.indice_modelo} del modelo</span>
                    </div>
                  </td>
                  <td className="py-2 pr-3">
                    <Input value={c.material_sap ?? ''} placeholder="Sin definir" onChange={(e) => cambiar(c.id, { material_sap: e.target.value })} aria-label={`Material SAP de ${c.nombre}`} className="h-8 w-40" />
                  </td>
                  <td className="py-2 pr-3">
                    <Input value={c.unidad_sap} onChange={(e) => cambiar(c.id, { unidad_sap: e.target.value })} aria-label="Unidad" className="h-8 w-20" />
                  </td>
                  <td className="py-2 pr-3">
                    <div className="flex items-center gap-2">
                      <Input type="number" min={1} max={8} value={c.equivale_piezas} onChange={(e) => cambiar(c.id, { equivale_piezas: Number(e.target.value) })} aria-label="Equivale a piezas" className="h-8 w-16" />
                      <span className="text-tinta-2">{c.equivale_piezas === 1 ? 'pieza' : 'piezas'}</span>
                    </div>
                  </td>
                  <td className="py-2">
                    <Switch checked={c.activa} onCheckedChange={(v) => cambiar(c.id, { activa: v })} aria-label={`Contar ${c.nombre}`} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Seccion>
      <Seccion titulo="Pollos equivalentes" texto="Se calculan desde las piezas: suma de piezas (con su equivalencia) dividida entre las piezas que salen de un pollo.">
        <div className="flex items-center gap-2">
          <Input type="number" min={1} max={40} value={p.piezas_por_pollo} onChange={(e) => setP({ ...p, piezas_por_pollo: Number(e.target.value) })} className="h-9 w-20" aria-label="Piezas por pollo" />
          <span className="text-sm text-tinta-2">piezas por pollo. Con el corte en 8, la pierna entera equivale a 2 (pierna y encuentro).</span>
        </div>
      </Seccion>
      <div className="flex justify-end gap-3">
        <Button type="button" variant="ghost" disabled={!cambiado} onClick={() => setP(remoto.data!)}>
          Descartar
        </Button>
        <Button type="submit" disabled={!cambiado || guardar.isPending} className="h-9 px-4">
          Guardar piezas
        </Button>
      </div>
    </form>
  )
}
