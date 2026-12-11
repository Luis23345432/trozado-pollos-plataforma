import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Seccion } from './ConfigBatches'

type Modelo = { id: number; nombre: string; version: string; sha256: string | null; umbral: number; imgsz: number }

export function ConfigModelo() {
  const qc = useQueryClient()
  const remoto = useQuery({ queryKey: ['admin-modelo'], queryFn: () => api<Modelo | null>('/api/admin/modelo') })
  const [umbral, setUmbral] = useState(0.15)
  useEffect(() => {
    if (remoto.data) setUmbral(remoto.data.umbral)
  }, [remoto.data])
  const guardar = useMutation({
    mutationFn: () => api<Modelo>('/api/admin/modelo', { method: 'PUT', json: { umbral } }),
    onSuccess: (r) => {
      qc.setQueryData(['admin-modelo'], r)
      toast.success('Umbral guardado. El servicio de visión lo aplica en unos segundos.')
    },
    onError: (e) => toast.error(e.message),
  })
  const m = remoto.data
  if (!m) return <p className="text-tinta-2">{remoto.isLoading ? 'Cargando…' : 'No hay un modelo activo.'}</p>
  return (
    <div className="flex flex-col gap-4">
      <Seccion titulo="Modelo activo" texto="Cada pieza contada queda ligada al modelo que la contó.">
        <dl className="grid gap-3 sm:grid-cols-3">
          <div>
            <dt className="text-sm text-tinta-2">Modelo</dt>
            <dd className="font-medium">{m.nombre} {m.version}</dd>
          </div>
          <div>
            <dt className="text-sm text-tinta-2">Tamaño de entrada</dt>
            <dd className="font-medium">{m.imgsz} px</dd>
          </div>
          <div className="min-w-0">
            <dt className="text-sm text-tinta-2">Huella de los pesos (SHA-256)</dt>
            <dd className="truncate font-mono text-xs" title={m.sha256 ?? ''}>{m.sha256 ?? 'Sin registrar'}</dd>
          </div>
        </dl>
      </Seccion>
      <Seccion titulo="Umbral de confianza" texto="Detecciones por debajo de este valor se descartan. Más bajo cuenta más piezas dudosas; más alto puede dejar piezas sin contar.">
        <form
          className="max-w-lg space-y-3"
          onSubmit={(e) => {
            e.preventDefault()
            guardar.mutate()
          }}
        >
          <div className="flex items-center gap-4">
            <input type="range" min={0.05} max={0.75} step={0.01} value={umbral} onChange={(e) => setUmbral(Number(e.target.value))} className="flex-1 accent-[var(--tinta)]" aria-label="Umbral de confianza" />
            <span className="ancho cifras w-14 text-right text-xl font-semibold">{umbral.toFixed(2)}</span>
          </div>
          <p className="text-sm text-tinta-2">
            El valor 0.15 salió del barrido de umbrales en validación del modelo v1: es el que dio el conteo más exacto.
          </p>
          <div className="flex justify-end gap-3">
            <Button type="button" variant="ghost" disabled={umbral === m.umbral} onClick={() => setUmbral(m.umbral)}>
              Descartar
            </Button>
            <Button type="submit" disabled={umbral === m.umbral || guardar.isPending}>
              Guardar umbral
            </Button>
          </div>
        </form>
      </Seccion>
    </div>
  )
}
