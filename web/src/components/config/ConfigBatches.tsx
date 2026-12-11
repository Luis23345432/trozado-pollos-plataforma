import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, X } from 'lucide-react'
import { toast } from 'sonner'
import { api, conParametros, type ConfigBatch, type EnVivo, type Modo } from '@/lib/api'
import { useApp } from '@/lib/contexto'
import { duracion, entre, hora, num } from '@/lib/formato'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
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

const MODOS: { valor: Modo; titulo: string; texto: string }[] = [
  { valor: 'manual', titulo: 'Manual', texto: 'Un administrador abre y cierra cada batch desde esta página.' },
  { valor: 'duracion', titulo: 'Por duración', texto: 'Cada batch dura un tiempo fijo y se cierra solo. En vivo muestra cuánto falta.' },
  { valor: 'meta', titulo: 'Por meta de piezas', texto: 'El batch se cierra solo al llegar a una cantidad de piezas.' },
  { valor: 'horario', titulo: 'Por turnos', texto: 'Un batch por turno: se abre con la primera pieza del turno y se cierra al terminar.' },
  { valor: 'inactividad', titulo: 'Por pausa en la faja', texto: 'Se abre con la primera pieza y se cierra cuando la faja se detiene un tiempo.' },
]

export function Seccion({ titulo, texto, children }: { titulo: string; texto?: string; children: React.ReactNode }) {
  return (
    <section className="panel grid gap-5 p-5 lg:grid-cols-[260px_1fr] lg:gap-10">
      <div>
        <h2 className="ancho text-lg font-semibold">{titulo}</h2>
        {texto && <p className="mt-1 text-sm text-tinta-2">{texto}</p>}
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  )
}

function BatchActual({ idManual }: { idManual: boolean }) {
  const { lineaId } = useApp()
  const qc = useQueryClient()
  const [codigo, setCodigo] = useState('')
  const vivo = useQuery({
    queryKey: ['en-vivo', lineaId],
    queryFn: () => api<EnVivo>(`/api/en-vivo/${lineaId}`),
    refetchInterval: 5000,
  })
  const refrescar = () => qc.invalidateQueries({ queryKey: ['en-vivo', lineaId] })
  const abrir = useMutation({
    mutationFn: () => api<{ codigo: string }>(`/api/admin/lineas/${lineaId}/abrir-batch`, { method: 'POST', json: { codigo: codigo || null } }),
    onSuccess: (r) => {
      toast.success(`Batch ${r.codigo} abierto`)
      setCodigo('')
      refrescar()
    },
    onError: (e) => toast.error(e.message),
  })
  const b = vivo.data?.batch
  const cerrar = useMutation({
    mutationFn: () => api(`/api/admin/batches/${b!.id}/cerrar`, { method: 'POST' }),
    onSuccess: () => {
      toast.success(`Batch ${b!.codigo} cerrado`)
      refrescar()
    },
    onError: (e) => toast.error(e.message),
  })

  return (
    <Seccion titulo="Batch actual" texto="Abre o cierra el batch a mano. Funciona en cualquier modo.">
      {b ? (
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="ancho text-2xl font-semibold">{b.codigo}</p>
            <p className="text-sm text-tinta-2">
              {num(b.total)} piezas, abierto a las {hora(b.inicio)} (hace {duracion(entre(b.inicio, new Date()))})
            </p>
          </div>
          <AlertDialog>
            <AlertDialogTrigger render={<Button />}>Cerrar batch</AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>¿Cerrar el batch {b.codigo}?</AlertDialogTitle>
                <AlertDialogDescription>
                  Lleva {num(b.total)} piezas. Al cerrarlo queda listo para enviarse a SAP.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Seguir contando</AlertDialogCancel>
                <AlertDialogAction onClick={() => cerrar.mutate()}>Cerrar batch</AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      ) : (
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            abrir.mutate()
          }}
        >
          <div className="space-y-1.5">
            <Label htmlFor="nuevo-codigo">Código {idManual ? '' : '(opcional)'}</Label>
            <Input
              id="nuevo-codigo"
              value={codigo}
              onChange={(e) => setCodigo(e.target.value)}
              placeholder={idManual ? 'Ej. 2634400101' : 'Se genera con el patrón'}
              required={idManual}
              className="h-9 w-64"
            />
          </div>
          <Button type="submit" className="h-9" disabled={abrir.isPending}>
            Abrir batch
          </Button>
          <p className="w-full text-sm text-tinta-2">No hay ningún batch en proceso en esta línea.</p>
        </form>
      )}
    </Seccion>
  )
}

function Numero({ id, etiqueta, unidad, valor, cambiar }: { id: string; etiqueta: string; unidad: string; valor: number | null; cambiar: (n: number | null) => void }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{etiqueta}</Label>
      <div className="flex items-center gap-2">
        <Input
          id={id}
          type="number"
          min={1}
          value={valor ?? ''}
          onChange={(e) => cambiar(e.target.value ? Number(e.target.value) : null)}
          className="h-9 w-32"
          required
        />
        <span className="text-sm text-tinta-2">{unidad}</span>
      </div>
    </div>
  )
}

function VistaPrevia({ patron }: { patron: string }) {
  const { lineaId } = useApp()
  const [valor, setValor] = useState(patron)
  useEffect(() => {
    const t = window.setTimeout(() => setValor(patron), 300)
    return () => window.clearTimeout(t)
  }, [patron])
  const q = useQuery({
    queryKey: ['vista-previa', valor, lineaId],
    queryFn: () =>
      api<{ valido: boolean; mensaje?: string; ejemplos?: string[] }>(conParametros('/api/admin/vista-previa-codigo', { patron: valor, linea_id: lineaId })),
    enabled: valor.length > 0,
  })
  if (!q.data) return null
  return q.data.valido ? (
    <p className="text-sm text-tinta-2">
      Así se verán hoy: <span className="ancho font-semibold text-tinta">{q.data.ejemplos?.join(', ')}</span>…
    </p>
  ) : (
    <p className="text-sm font-medium text-destructive">{q.data.mensaje}</p>
  )
}

export function ConfigBatches() {
  const { lineaId } = useApp()
  const qc = useQueryClient()
  const remoto = useQuery({
    queryKey: ['config-batch', lineaId],
    queryFn: () => api<ConfigBatch>(`/api/admin/lineas/${lineaId}/config-batch`),
  })
  const [cfg, setCfg] = useState<ConfigBatch | null>(null)
  const patronRef = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (remoto.data) setCfg(remoto.data)
  }, [remoto.data])

  const guardar = useMutation({
    mutationFn: (c: ConfigBatch) =>
      api<ConfigBatch>(`/api/admin/lineas/${lineaId}/config-batch`, {
        method: 'PUT',
        json: {
          modo: c.modo,
          duracion_min: c.duracion_min,
          meta_piezas: c.meta_piezas,
          inactividad_min: c.inactividad_min,
          horarios: c.horarios,
          abrir_con_pieza: c.abrir_con_pieza,
          id_modo: c.id_modo,
          id_patron: c.id_patron,
        },
      }),
    onSuccess: (r) => {
      qc.setQueryData(['config-batch', lineaId], r)
      toast.success('Configuración de batches guardada')
    },
    onError: (e) => toast.error(e.message),
  })

  if (!cfg) return <p className="text-tinta-2">Cargando…</p>
  const poner = (cambios: Partial<ConfigBatch>) => setCfg({ ...cfg, ...cambios })
  const cambiado = JSON.stringify(cfg) !== JSON.stringify(remoto.data)

  function insertar(token: string) {
    const el = patronRef.current
    const i = el?.selectionStart ?? cfg!.id_patron.length
    const j = el?.selectionEnd ?? i
    const nuevo = cfg!.id_patron.slice(0, i) + `{${token}}` + cfg!.id_patron.slice(j)
    poner({ id_patron: nuevo })
    requestAnimationFrame(() => {
      el?.focus()
      el?.setSelectionRange(i + token.length + 2, i + token.length + 2)
    })
  }

  return (
    <div className="flex flex-col gap-4">
      <BatchActual idManual={remoto.data?.id_modo === 'manual'} />

      <form
        className="flex flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault()
          guardar.mutate(cfg)
        }}
      >
        <Seccion titulo="Cómo se abren y cierran" texto="El cambio aplica desde el próximo batch. El batch en proceso conserva su duración o meta.">
          <div className="grid gap-2" role="radiogroup" aria-label="Modo de batch">
            {MODOS.map((m) => (
              <label
                key={m.valor}
                className={cn(
                  'flex cursor-pointer gap-3 rounded-lg border border-filete p-3 transition-colors hover:bg-superficie-2',
                  cfg.modo === m.valor && 'border-tinta bg-superficie-2',
                )}
              >
                <input type="radio" name="modo" value={m.valor} checked={cfg.modo === m.valor} onChange={() => poner({ modo: m.valor })} className="mt-1 accent-[var(--tinta)]" />
                <span>
                  <span className="block font-medium">{m.titulo}</span>
                  <span className="block text-sm text-tinta-2">{m.texto}</span>
                </span>
              </label>
            ))}
          </div>

          <div className="mt-5 flex flex-wrap items-end gap-6">
            {cfg.modo === 'duracion' && (
              <Numero id="duracion" etiqueta="Duración de cada batch" unidad="minutos" valor={cfg.duracion_min} cambiar={(n) => poner({ duracion_min: n })} />
            )}
            {cfg.modo === 'meta' && (
              <Numero id="meta" etiqueta="Piezas por batch" unidad="piezas" valor={cfg.meta_piezas} cambiar={(n) => poner({ meta_piezas: n })} />
            )}
            {cfg.modo === 'inactividad' && (
              <Numero id="pausa" etiqueta="Cerrar tras una pausa de" unidad="minutos sin piezas" valor={cfg.inactividad_min} cambiar={(n) => poner({ inactividad_min: n })} />
            )}
            {(cfg.modo === 'duracion' || cfg.modo === 'meta') && (
              <label className="flex items-center gap-3 pb-1.5">
                <Switch checked={cfg.abrir_con_pieza} onCheckedChange={(v) => poner({ abrir_con_pieza: v })} />
                <span className="text-sm">Abrir el siguiente batch solo, con la próxima pieza</span>
              </label>
            )}
            {cfg.modo === 'horario' && (
              <div className="w-full space-y-2">
                <Label>Turnos (hora de la planta)</Label>
                {cfg.horarios.map((h, i) => (
                  <div key={i} className="flex items-center gap-2">
                    <span className="w-16 text-sm text-tinta-2">Turno {i + 1}</span>
                    <Input type="time" value={h.inicio} aria-label={`Inicio del turno ${i + 1}`} className="h-9 w-32" required
                      onChange={(e) => poner({ horarios: cfg.horarios.map((x, k) => (k === i ? { ...x, inicio: e.target.value } : x)) })} />
                    <span className="text-sm text-tinta-2">a</span>
                    <Input type="time" value={h.fin} aria-label={`Fin del turno ${i + 1}`} className="h-9 w-32" required
                      onChange={(e) => poner({ horarios: cfg.horarios.map((x, k) => (k === i ? { ...x, fin: e.target.value } : x)) })} />
                    <Button type="button" variant="ghost" size="icon-sm" aria-label={`Quitar turno ${i + 1}`}
                      onClick={() => poner({ horarios: cfg.horarios.filter((_, k) => k !== i) })}>
                      <X />
                    </Button>
                  </div>
                ))}
                {cfg.horarios.length < 6 && (
                  <Button type="button" variant="outline" size="sm"
                    onClick={() => poner({ horarios: [...cfg.horarios, cfg.horarios.length ? { inicio: cfg.horarios.at(-1)!.fin, fin: '22:00' } : { inicio: '06:00', fin: '14:00' }] })}>
                    <Plus /> Agregar turno
                  </Button>
                )}
                <p className="text-sm text-tinta-2">Un turno puede pasar la medianoche, por ejemplo de 22:00 a 06:00.</p>
              </div>
            )}
          </div>
        </Seccion>

        <Seccion titulo="Código del batch" texto="Todavía no está definido qué número usará la planta. Elige un patrón o escribe el código al abrir cada batch.">
          <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label="Código del batch">
            {[
              { valor: 'automatico' as const, titulo: 'Automático', texto: 'Se arma con el patrón de abajo.' },
              { valor: 'manual' as const, titulo: 'Escrito a mano', texto: 'El administrador lo escribe al abrir el batch. Los batches que se abren solos usan el patrón.' },
            ].map((o) => (
              <label key={o.valor} className={cn('flex cursor-pointer gap-3 rounded-lg border border-filete p-3 hover:bg-superficie-2', cfg.id_modo === o.valor && 'border-tinta bg-superficie-2')}>
                <input type="radio" name="id_modo" checked={cfg.id_modo === o.valor} onChange={() => poner({ id_modo: o.valor })} className="mt-1 accent-[var(--tinta)]" />
                <span>
                  <span className="block font-medium">{o.titulo}</span>
                  <span className="block text-sm text-tinta-2">{o.texto}</span>
                </span>
              </label>
            ))}
          </div>
          <div className="mt-5 space-y-2">
            <Label htmlFor="patron">Patrón</Label>
            <Input id="patron" ref={patronRef} value={cfg.id_patron} onChange={(e) => poner({ id_patron: e.target.value })} className="ancho h-10 max-w-md text-base" required />
            <VistaPrevia patron={cfg.id_patron} />
            <div className="flex flex-wrap gap-1.5 pt-1">
              {Object.entries(cfg.tokens).map(([t, desc]) => (
                <button key={t} type="button" onClick={() => insertar(t)} title={`Insertar ${desc}`}
                  className="rounded-md border border-filete px-2 py-1 text-left text-xs hover:bg-superficie-2">
                  <span className="font-semibold">{`{${t}}`}</span> <span className="text-tinta-2">{desc}</span>
                </button>
              ))}
            </div>
            <p className="text-sm text-tinta-2">
              Ejemplo con el formato del lote SAP de 10 dígitos: <button type="button" className="font-semibold underline-offset-4 hover:underline" onClick={() => poner({ id_patron: '{AA}{DDD}001{NN}' })}>{'{AA}{DDD}001{NN}'}</button>
            </p>
          </div>
        </Seccion>

        <div className="sticky bottom-0 -mx-1 flex items-center justify-end gap-3 bg-plano/90 px-1 py-3 backdrop-blur">
          {cambiado && <span className="text-sm text-tinta-2">Hay cambios sin guardar</span>}
          <Button type="button" variant="ghost" disabled={!cambiado} onClick={() => setCfg(remoto.data!)}>
            Descartar
          </Button>
          <Button type="submit" disabled={!cambiado || guardar.isPending} className="h-9 px-4">
            Guardar configuración
          </Button>
        </div>
      </form>
    </div>
  )
}
