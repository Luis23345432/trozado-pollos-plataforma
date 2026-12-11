import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { num1 } from '@/lib/formato'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Seccion } from './ConfigBatches'

type Camara = {
  id: number
  linea_id: number
  nombre: string
  fuente: string | null
  linea_conteo: [number, number, number, number]
  sentido: 'ambos' | 'positivo' | 'negativo'
  activa: boolean
  estado: { fps?: number; fuente?: string; video_url?: string; resolucion?: [number, number] }
  ultimo_latido: string | null
}

/** Editor de la línea de conteo: dos puntos que se arrastran sobre un cuadro del video. */
function EditorLinea({ camara, linea, sentido, cambiar }: { camara: Camara; linea: Camara['linea_conteo']; sentido: Camara['sentido']; cambiar: (l: Camara['linea_conteo']) => void }) {
  const svg = useRef<SVGSVGElement>(null)
  const [arrastre, setArrastre] = useState<0 | 1 | null>(null)
  const [cuadro, setCuadro] = useState(0)
  const url = camara.estado.video_url?.replace('video.mjpg', 'cuadro.jpg')
  const [ancho, alto] = camara.estado.resolucion ?? [1280, 720]

  function mover(e: React.PointerEvent) {
    if (arrastre === null || !svg.current) return
    const r = svg.current.getBoundingClientRect()
    const x = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width))
    const y = Math.min(1, Math.max(0, (e.clientY - r.top) / r.height))
    const n = [...linea] as Camara['linea_conteo']
    n[arrastre * 2] = Math.round(x * 1000) / 1000
    n[arrastre * 2 + 1] = Math.round(y * 1000) / 1000
    cambiar(n)
  }

  const [x1, y1, x2, y2] = linea.map((v, i) => v * (i % 2 ? alto : ancho))
  const largo = Math.hypot(x2 - x1, y2 - y1) || 1
  const signo = sentido === 'negativo' ? -1 : 1
  const nx = ((y2 - y1) / largo) * signo
  const ny = (-(x2 - x1) / largo) * signo
  const mx = (x1 + x2) / 2
  const my = (y1 + y2) / 2

  return (
    <div className="space-y-2">
      <div className="relative overflow-hidden rounded-lg bg-faja" style={{ aspectRatio: `${ancho} / ${alto}` }}>
        {url && <img src={`${url}?n=${cuadro}`} alt="Cuadro actual de la cámara" className="absolute inset-0 h-full w-full object-contain" />}
        <svg
          ref={svg}
          viewBox={`0 0 ${ancho} ${alto}`}
          className="absolute inset-0 h-full w-full touch-none"
          onPointerMove={mover}
          onPointerUp={() => setArrastre(null)}
          onPointerLeave={() => setArrastre(null)}
        >
          <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#000" strokeOpacity={0.6} strokeWidth={10} strokeLinecap="round" />
          <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#fff" strokeWidth={5} strokeLinecap="round" />
          {sentido !== 'ambos' && (
            <g stroke="#fff" strokeWidth={5} strokeLinecap="round" fill="none">
              <line x1={mx} y1={my} x2={mx + nx * 70} y2={my + ny * 70} />
              <polyline points={`${mx + nx * 70 - ny * 18 - nx * 22},${my + ny * 70 + nx * 18 - ny * 22} ${mx + nx * 70},${my + ny * 70} ${mx + nx * 70 + ny * 18 - nx * 22},${my + ny * 70 - nx * 18 - ny * 22}`} />
            </g>
          )}
          {[0, 1].map((i) => (
            <circle
              key={i}
              cx={i ? x2 : x1}
              cy={i ? y2 : y1}
              r={18}
              fill={arrastre === i ? '#fff' : '#16202a'}
              stroke="#fff"
              strokeWidth={5}
              className="cursor-grab"
              role="slider"
              aria-label={`Punto ${i + 1} de la línea de conteo`}
              onPointerDown={(e) => {
                ;(e.target as Element).setPointerCapture(e.pointerId)
                setArrastre(i as 0 | 1)
              }}
            />
          ))}
        </svg>
      </div>
      <div className="flex items-center justify-between text-sm text-tinta-2">
        <span>Arrastra los dos puntos. Cada pieza se cuenta cuando su centro cruza la línea.</span>
        <Button type="button" variant="ghost" size="sm" onClick={() => setCuadro((n) => n + 1)}>
          Actualizar imagen
        </Button>
      </div>
    </div>
  )
}

export function ConfigCamara() {
  const qc = useQueryClient()
  const remoto = useQuery({ queryKey: ['admin-camaras'], queryFn: () => api<Camara[]>('/api/admin/camaras') })
  const [c, setC] = useState<Camara | null>(null)
  useEffect(() => {
    if (remoto.data?.length) setC((actual) => actual ?? remoto.data[0])
  }, [remoto.data])
  const guardar = useMutation({
    mutationFn: (d: Camara) =>
      api<Camara>(`/api/admin/camaras/${d.id}`, {
        method: 'PUT',
        json: { nombre: d.nombre, fuente: d.fuente || null, linea_conteo: d.linea_conteo, sentido: d.sentido },
      }),
    onSuccess: (r) => {
      setC(r)
      qc.invalidateQueries({ queryKey: ['admin-camaras'] })
      toast.success('Cámara guardada. El servicio de visión toma los cambios en unos segundos.')
    },
    onError: (e) => toast.error(e.message),
  })
  if (!c) return <p className="text-tinta-2">Cargando…</p>
  const original = remoto.data?.find((x) => x.id === c.id)
  const cambiado = JSON.stringify([c.nombre, c.fuente, c.linea_conteo, c.sentido]) !== JSON.stringify([original?.nombre, original?.fuente, original?.linea_conteo, original?.sentido])

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        guardar.mutate(c)
      }}
    >
      <Seccion titulo="Línea de conteo" texto="Ubícala donde las piezas ya están separadas y bien visibles, de lado a lado de la faja.">
        <EditorLinea camara={c} linea={c.linea_conteo} sentido={c.sentido} cambiar={(l) => setC({ ...c, linea_conteo: l })} />
        <fieldset className="mt-4">
          <legend className="mb-2 text-sm font-medium">Sentido en que se cuenta</legend>
          <div className="flex flex-wrap gap-2">
            {[
              ['ambos', 'En ambos sentidos'],
              ['positivo', 'Solo en el sentido de la flecha'],
              ['negativo', 'Solo en el sentido contrario'],
            ].map(([v, t]) => (
              <label key={v} className={cn('flex cursor-pointer items-center gap-2 rounded-lg border border-filete px-3 py-2 text-sm hover:bg-superficie-2', c.sentido === v && 'border-tinta bg-superficie-2')}>
                <input type="radio" name="sentido" checked={c.sentido === v} onChange={() => setC({ ...c, sentido: v as Camara['sentido'] })} className="accent-[var(--tinta)]" />
                {t}
              </label>
            ))}
          </div>
        </fieldset>
      </Seccion>
      <Seccion titulo="Cámara" texto="La fuente es la dirección de la cámara IP (rtsp://…), la ruta de un video o faja_simulada.">
        <div className="grid max-w-xl gap-4">
          <div className="space-y-1.5">
            <Label htmlFor="cam-nombre">Nombre</Label>
            <Input id="cam-nombre" value={c.nombre} onChange={(e) => setC({ ...c, nombre: e.target.value })} className="h-9" required />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="cam-fuente">Fuente de video</Label>
            <Input id="cam-fuente" value={c.fuente ?? ''} onChange={(e) => setC({ ...c, fuente: e.target.value })} className="h-9" placeholder="rtsp://usuario:clave@192.168.1.20:554/stream1" />
            <p className="text-sm text-tinta-2">Un cambio de fuente se aplica al reiniciar el servicio de visión.</p>
          </div>
          <p className="text-sm text-tinta-2">
            Ahora: {c.estado.fuente ?? 'sin datos'}
            {c.estado.resolucion ? `, ${c.estado.resolucion[0]} × ${c.estado.resolucion[1]} px` : ''}
            {c.estado.fps != null ? `, ${num1(c.estado.fps)} fps` : ''}
          </p>
        </div>
      </Seccion>
      <div className="flex justify-end gap-3">
        <Button type="button" variant="ghost" disabled={!cambiado} onClick={() => original && setC(original)}>
          Descartar
        </Button>
        <Button type="submit" disabled={!cambiado || guardar.isPending} className="h-9 px-4">
          Guardar cámara
        </Button>
      </div>
    </form>
  )
}
