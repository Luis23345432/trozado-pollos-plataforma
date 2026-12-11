import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Download } from 'lucide-react'
import { toast } from 'sonner'
import { api, type DetalleBatch as Detalle } from '@/lib/api'
import { useApp } from '@/lib/contexto'
import { duracion, entre, fechaHora, hora, MODOS, MOTIVOS, num, num1 } from '@/lib/formato'
import { BarrasApiladas } from '@/components/historico/BarrasApiladas'
import { EstadoSap } from '@/components/EstadoSap'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'

const ACCIONES: Record<string, string> = {
  abrir_batch: 'Abrió el batch',
  cerrar_batch: 'Cerró el batch',
  editar_batch: 'Editó el batch',
  reenviar_sap: 'Pidió reenviar a SAP',
}

function Editar({ b }: { b: Detalle }) {
  const qc = useQueryClient()
  const [abierto, setAbierto] = useState(false)
  const [codigo, setCodigo] = useState(b.codigo)
  const [notas, setNotas] = useState(b.notas ?? '')
  const guardar = useMutation({
    mutationFn: () => api(`/api/admin/batches/${b.id}`, { method: 'PATCH', json: { codigo, notas } }),
    onSuccess: () => {
      toast.success('Batch actualizado')
      setAbierto(false)
      qc.invalidateQueries({ queryKey: ['batch', String(b.id)] })
    },
    onError: (e) => toast.error(e.message),
  })
  const bloqueado = b.envio_sap?.estado === 'enviado'
  return (
    <Dialog open={abierto} onOpenChange={setAbierto}>
      <DialogTrigger render={<Button variant="outline" />}>Editar código y notas</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Editar batch</DialogTitle>
        </DialogHeader>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault()
            guardar.mutate()
          }}
        >
          <div className="space-y-1.5">
            <Label htmlFor="codigo">Código del batch</Label>
            <Input id="codigo" value={codigo} onChange={(e) => setCodigo(e.target.value)} disabled={bloqueado} required />
            <p className="text-sm text-tinta-2">
              {bloqueado
                ? 'Ya se envió a SAP: el código no se puede cambiar.'
                : 'Si el batch está por enviarse a SAP, se enviará con el código nuevo.'}
            </p>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="notas">Notas</Label>
            <textarea
              id="notas"
              value={notas}
              onChange={(e) => setNotas(e.target.value)}
              rows={3}
              className="w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/30"
            />
          </div>
          <DialogFooter>
            <Button type="submit" disabled={guardar.isPending}>
              Guardar cambios
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function Acciones({ b }: { b: Detalle }) {
  const qc = useQueryClient()
  const refrescar = () => qc.invalidateQueries({ queryKey: ['batch', String(b.id)] })
  const cerrar = useMutation({
    mutationFn: () => api(`/api/admin/batches/${b.id}/cerrar`, { method: 'POST' }),
    onSuccess: () => {
      toast.success(`Batch ${b.codigo} cerrado`)
      refrescar()
    },
    onError: (e) => toast.error(e.message),
  })
  const reenviar = useMutation({
    mutationFn: () => api<{ estado: string; ultimo_error: string | null }>(`/api/admin/batches/${b.id}/reenviar-sap`, { method: 'POST' }),
    onSuccess: (r) => {
      if (r.estado === 'enviado') toast.success('Enviado a SAP')
      else toast.error(`No se pudo enviar: ${r.ultimo_error ?? 'error desconocido'}`)
      refrescar()
    },
    onError: (e) => toast.error(e.message),
  })
  return (
    <div className="flex flex-wrap gap-2">
      {b.estado === 'en_proceso' && (
        <AlertDialog>
          <AlertDialogTrigger render={<Button />}>Cerrar batch</AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>¿Cerrar el batch {b.codigo}?</AlertDialogTitle>
              <AlertDialogDescription>
                Lleva {num(b.total)} piezas. Al cerrarlo queda listo para enviarse a SAP y las piezas siguientes irán al
                próximo batch.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Seguir contando</AlertDialogCancel>
              <AlertDialogAction onClick={() => cerrar.mutate()}>Cerrar batch</AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      )}
      <Editar b={b} />
      {b.estado === 'cerrado' && b.origen !== 'demo' && (
        <Button variant="outline" onClick={() => reenviar.mutate()} disabled={reenviar.isPending}>
          {b.envio_sap?.estado === 'enviado' ? 'Volver a enviar' : 'Enviar ahora'}
        </Button>
      )}
    </div>
  )
}

export function DetalleBatch() {
  const { id } = useParams()
  const { esAdmin, color } = useApp()
  const { data: b, error } = useQuery({
    queryKey: ['batch', id],
    queryFn: () => api<Detalle>(`/api/batches/${id}`),
    refetchInterval: (q) => (q.state.data?.estado === 'en_proceso' ? 5000 : false),
  })

  if (error) return <p className="py-16 text-center text-tinta-2">{error.message}</p>
  if (!b) return <p className="py-16 text-center text-tinta-2">Cargando…</p>

  const fin = b.fin ?? new Date().toISOString()
  const datos = [
    ['Inicio', fechaHora(b.inicio)],
    ['Fin', b.fin ? fechaHora(b.fin) : 'En curso'],
    ['Duración', duracion(entre(b.inicio, fin))],
    ['Modo', MODOS[b.modo]],
    ['Se abrió', `${MOTIVOS[b.motivo_apertura] ?? b.motivo_apertura}${b.abierto_por ? `, por ${b.abierto_por}` : ''}`],
    ['Se cerró', b.motivo_cierre ? `${MOTIVOS[b.motivo_cierre] ?? b.motivo_cierre}${b.cerrado_por ? `, por ${b.cerrado_por}` : ''}` : 'Todavía no'],
  ]
  const estadoSap = b.estado === 'en_proceso' ? 'en_proceso' : (b.envio_sap?.estado ?? 'sin_envio')

  return (
    <div className="flex flex-col gap-4">
      <Link to="/historico" className="inline-flex w-fit items-center gap-1.5 text-sm font-medium text-tinta-2 hover:text-tinta">
        <ArrowLeft className="size-4" /> Histórico
      </Link>

      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-tinta-2">
            Batch de {b.linea.nombre}
            {b.origen === 'demo' && ', datos de ejemplo'}
          </p>
          <h1 className="ancho-max text-[2.4rem] leading-tight font-semibold tracking-tight">{b.codigo}</h1>
          <EstadoSap estado={estadoSap} adaptador={b.envio_sap?.adaptador} />
        </div>
        <div className="flex flex-wrap gap-2">
          {esAdmin && <Acciones b={b} />}
          <a
            href={`/api/batches/${b.id}/piezas.csv`}
            className="inline-flex h-8 items-center gap-2 rounded-lg border border-filete bg-superficie px-3 text-sm font-medium hover:bg-superficie-2"
          >
            <Download className="size-4" /> Piezas una por una (CSV)
          </a>
        </div>
      </header>

      <div className="grid gap-4 lg:grid-cols-[minmax(300px,380px)_1fr]">
        <section className="panel flex flex-col gap-4 p-5" aria-label="Conteo del batch">
          <div>
            <p className="ancho-max text-[4rem] leading-none font-semibold tracking-tight">{num(b.total)}</p>
            <p className="mt-1 text-tinta-2">piezas</p>
          </div>
          <ul className="divide-y divide-filete">
            {b.clases.map((c) => {
              const n = b.por_clase[c.id] ?? 0
              return (
                <li key={c.id} className="flex items-center gap-3 py-2">
                  <span className="h-6 w-1.5 rounded-full" style={{ background: color(c.color) }} aria-hidden />
                  <span className="flex-1">
                    {c.nombre}
                    {b.materiales[c.id] && <span className="ml-2 text-sm text-tinta-3">{b.materiales[c.id]}</span>}
                  </span>
                  <span className="cifras text-sm text-tinta-2">{b.total ? Math.round((n / b.total) * 100) : 0} %</span>
                  <span className="ancho cifras w-20 text-right text-lg font-semibold">{num(n)}</span>
                </li>
              )
            })}
          </ul>
          <div className="flex items-baseline justify-between border-t border-filete pt-3">
            <span className="text-tinta-2">Pollos equivalentes</span>
            <span className="ancho cifras text-xl font-semibold">{num1(b.pollos_equivalentes)}</span>
          </div>
        </section>

        <div className="flex min-w-0 flex-col gap-4">
          <dl className="panel grid grid-cols-2 gap-x-6 gap-y-3 p-5 sm:grid-cols-3">
            {datos.map(([e, v]) => (
              <div key={e}>
                <dt className="text-sm text-tinta-2">{e}</dt>
                <dd className="font-medium">{v}</dd>
              </div>
            ))}
            {b.notas && (
              <div className="col-span-full">
                <dt className="text-sm text-tinta-2">Notas</dt>
                <dd>{b.notas}</dd>
              </div>
            )}
          </dl>
          <BarrasApiladas
            titulo={`Piezas cada ${b.minutos_por_tramo} ${b.minutos_por_tramo === 1 ? 'minuto' : 'minutos'}`}
            clases={b.clases}
            alto={240}
            filas={b.serie.map((s) => {
              const total = Object.values(s.por_clase).reduce((a, n) => a + n, 0)
              return { clave: s.t, etiqueta: hora(s.t), detalle: `Desde las ${hora(s.t)}`, total, por_clase: s.por_clase }
            })}
          />
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="panel p-5" aria-label="Envío a SAP">
          <h2 className="mb-3 font-medium">Envío a SAP</h2>
          {b.envio_sap ? (
            <div className="space-y-3 text-sm">
              <EstadoSap estado={b.envio_sap.estado} adaptador={b.envio_sap.adaptador} />
              <p className="text-tinta-2">
                {b.envio_sap.enviado
                  ? `${b.envio_sap.adaptador === 'archivo' ? 'Exportado' : 'Enviado'} el ${fechaHora(b.envio_sap.enviado)}`
                  : b.envio_sap.estado === 'error'
                    ? `Próximo intento a las ${hora(b.envio_sap.proximo_intento)}`
                    : 'En cola para enviarse'}
                {`, ${b.envio_sap.intentos} ${b.envio_sap.intentos === 1 ? 'intento' : 'intentos'}, adaptador "${b.envio_sap.adaptador}".`}
              </p>
              {b.envio_sap.ultimo_error && <p className="font-medium text-destructive">{b.envio_sap.ultimo_error}</p>}
              <details className="rounded-lg bg-superficie-2 p-3">
                <summary className="cursor-pointer font-medium">Datos que se envían</summary>
                <pre className="mt-2 max-h-80 overflow-auto text-xs leading-relaxed">{JSON.stringify(b.envio_sap.payload, null, 2)}</pre>
              </details>
            </div>
          ) : (
            <p className="text-sm text-tinta-2">
              {b.estado === 'en_proceso' ? 'Se prepara al cerrar el batch.' : 'Este batch no tiene envío (el envío a SAP está deshabilitado).'}
            </p>
          )}
        </section>
        <section className="panel p-5" aria-label="Historial">
          <h2 className="mb-3 font-medium">Historial</h2>
          {b.historial.length ? (
            <ol className="space-y-2 text-sm">
              {b.historial.map((h, i) => (
                <li key={i} className="flex gap-3">
                  <span className="cifras w-28 shrink-0 text-tinta-2">{fechaHora(h.ts)}</span>
                  <span>
                    {h.usuario ?? 'El sistema'}: {(ACCIONES[h.accion] ?? h.accion).toLowerCase()}
                    {h.accion === 'editar_batch' && h.detalle.codigo ? ` (código ${(h.detalle.codigo as string[])[0]} a ${(h.detalle.codigo as string[])[1]})` : ''}
                  </span>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-sm text-tinta-2">Sin registros.</p>
          )}
        </section>
      </div>
    </div>
  )
}
