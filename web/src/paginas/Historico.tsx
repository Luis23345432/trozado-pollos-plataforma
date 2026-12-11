import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, Download, Search } from 'lucide-react'
import { api, conParametros, type ListaBatches, type ResumenHistorico, type EstadoSap as Estado } from '@/lib/api'
import { useApp } from '@/lib/contexto'
import { duracion, entre, fecha, fechaCorta, fechaDeDia, hora, hoyPlanta, num, num1 } from '@/lib/formato'
import { cn } from '@/lib/utils'
import { BarrasApiladas } from '@/components/historico/BarrasApiladas'
import { EstadoSap, OPCIONES_SAP } from '@/components/EstadoSap'
import { Input } from '@/components/ui/input'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Button } from '@/components/ui/button'

const PRESETS = [
  { clave: 'hoy', texto: 'Hoy', dias: 0 },
  { clave: '7', texto: '7 días', dias: 6 },
  { clave: '30', texto: '30 días', dias: 29 },
  { clave: '90', texto: '90 días', dias: 89 },
]

function useFiltros() {
  const [p, setP] = useSearchParams()
  const rango = p.get('rango') ?? '30'
  const preset = PRESETS.find((x) => x.clave === rango)
  const hasta = preset ? hoyPlanta() : (p.get('hasta') ?? hoyPlanta())
  const desde = preset ? hoyPlanta(-preset.dias) : (p.get('desde') ?? hoyPlanta(-29))
  const cambiar = (cambios: Record<string, string | null>) => {
    const n = new URLSearchParams(p)
    for (const [k, v] of Object.entries(cambios)) {
      if (v) n.set(k, v)
      else n.delete(k)
    }
    if (!('pagina' in cambios)) n.delete('pagina')
    setP(n, { replace: true })
  }
  return {
    rango,
    desde,
    hasta,
    q: p.get('q') ?? '',
    sap: (p.get('sap') as Estado | null) ?? null,
    pagina: Number(p.get('pagina') ?? 1),
    cambiar,
  }
}

function RangoPersonalizado({ desde, hasta, activo, aplicar }: { desde: string; hasta: string; activo: boolean; aplicar: (d: string, h: string) => void }) {
  const [abierto, setAbierto] = useState(false)
  const [d, setD] = useState(desde)
  const [h, setH] = useState(hasta)
  useEffect(() => {
    setD(desde)
    setH(hasta)
  }, [desde, hasta, abierto])
  return (
    <Popover open={abierto} onOpenChange={setAbierto}>
      <PopoverTrigger
        className={cn(
          'h-8 rounded-md px-3 text-sm font-medium text-tinta-2 hover:text-tinta',
          activo && 'bg-superficie text-tinta shadow-sm',
        )}
      >
        {activo ? `${fechaCorta(fechaDeDia(desde))} – ${fechaCorta(fechaDeDia(hasta))}` : 'Otras fechas'}
      </PopoverTrigger>
      <PopoverContent align="start" className="w-72">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (d && h && d <= h) {
              aplicar(d, h)
              setAbierto(false)
            }
          }}
        >
          <label className="block text-sm">
            <span className="text-tinta-2">Desde</span>
            <Input type="date" value={d} max={h} onChange={(e) => setD(e.target.value)} className="mt-1" />
          </label>
          <label className="block text-sm">
            <span className="text-tinta-2">Hasta</span>
            <Input type="date" value={h} min={d} max={hoyPlanta()} onChange={(e) => setH(e.target.value)} className="mt-1" />
          </label>
          <Button type="submit" className="w-full" disabled={!d || !h || d > h}>
            Ver estas fechas
          </Button>
        </form>
      </PopoverContent>
    </Popover>
  )
}

function Buscador({ valor, cambiar }: { valor: string; cambiar: (q: string) => void }) {
  const [texto, setTexto] = useState(valor)
  useEffect(() => setTexto(valor), [valor])
  useEffect(() => {
    const t = window.setTimeout(() => texto !== valor && cambiar(texto.trim()), 350)
    return () => window.clearTimeout(t)
  }, [texto, valor, cambiar])
  return (
    <label className="relative">
      <span className="sr-only">Buscar batch</span>
      <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-tinta-3" />
      <Input value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Buscar batch en todas las fechas" className="h-8 w-64 pl-8" />
    </label>
  )
}

export function Historico() {
  const { lineaId, lineas } = useApp()
  const f = useFiltros()
  const buscando = f.q.length > 0
  const parametros = { linea_id: lineas.length > 1 ? lineaId : undefined }

  const resumen = useQuery({
    queryKey: ['historico', f.desde, f.hasta, parametros.linea_id],
    queryFn: () => api<ResumenHistorico>(conParametros('/api/historico/resumen', { desde: f.desde, hasta: f.hasta, ...parametros })),
    placeholderData: keepPreviousData,
  })
  const filtrosBatches = {
    desde: buscando ? undefined : f.desde,
    hasta: buscando ? undefined : f.hasta,
    q: f.q,
    estado_sap: f.sap,
    pagina: f.pagina,
    por_pagina: 25,
    ...parametros,
  }
  const lista = useQuery({
    queryKey: ['batches', filtrosBatches],
    queryFn: () => api<ListaBatches>(conParametros('/api/batches', filtrosBatches)),
    placeholderData: keepPreviousData,
  })

  const r = resumen.data
  const clases = r?.clases ?? []
  const unDia = f.desde === f.hasta

  return (
    <div className="flex flex-col gap-4">
      {/* Filtros: una sola fila sobre todo lo que afectan */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center rounded-lg bg-secondary p-0.5" role="group" aria-label="Rango de fechas">
          {PRESETS.map((p) => (
            <button
              key={p.clave}
              type="button"
              onClick={() => f.cambiar({ rango: p.clave, desde: null, hasta: null })}
              aria-pressed={f.rango === p.clave}
              className={cn(
                'h-8 rounded-md px-3 text-sm font-medium text-tinta-2 hover:text-tinta',
                f.rango === p.clave && 'bg-superficie text-tinta shadow-sm',
              )}
            >
              {p.texto}
            </button>
          ))}
          <RangoPersonalizado
            desde={f.desde}
            hasta={f.hasta}
            activo={f.rango === 'otro'}
            aplicar={(d, h) => f.cambiar({ rango: 'otro', desde: d, hasta: h })}
          />
        </div>
        <Select value={f.sap ?? 'todos'} onValueChange={(v) => f.cambiar({ sap: v === 'todos' ? null : (v as string) })}>
          <SelectTrigger aria-label="Estado en SAP" className="h-8 w-48 bg-superficie">
            <SelectValue>{OPCIONES_SAP.find((o) => o.valor === f.sap)?.texto ?? 'Todos los estados SAP'}</SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="todos">Todos los estados SAP</SelectItem>
            {OPCIONES_SAP.map((o) => (
              <SelectItem key={o.valor} value={o.valor}>
                {o.texto}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Buscador valor={f.q} cambiar={(q) => f.cambiar({ q: q || null })} />
        <a
          href={conParametros('/api/batches.csv', { ...filtrosBatches, pagina: undefined, por_pagina: undefined })}
          className="ml-auto inline-flex h-8 items-center gap-2 rounded-md border border-filete bg-superficie px-3 text-sm font-medium hover:bg-superficie-2"
        >
          <Download className="size-4" /> Exportar a Excel (CSV)
        </a>
      </div>

      <div className={cn('flex flex-col gap-4 transition-opacity', resumen.isFetching && resumen.isPlaceholderData && 'opacity-60')}>
        {r && (
          <section className="panel grid gap-6 p-5 md:grid-cols-[auto_1fr]" aria-label="Resumen del periodo">
            <div className="md:border-r md:border-filete md:pr-8">
              <p className="text-tinta-2">
                Piezas {unDia ? `del ${fecha(fechaDeDia(f.desde))}` : `del ${fecha(fechaDeDia(f.desde))} al ${fecha(fechaDeDia(f.hasta))}`}
              </p>
              <p className="ancho-max text-[3.5rem] leading-none font-semibold tracking-tight">{num(r.total)}</p>
            </div>
            <dl className="grid grid-cols-2 gap-x-8 gap-y-3 self-center sm:grid-cols-4">
              {[
                ['Pollos equivalentes', num1(r.pollos_equivalentes)],
                ['Batches', num(r.batches)],
                ['Días con producción', num(r.dias_con_produccion)],
                ['Piezas sin batch', num(r.sin_batch)],
              ].map(([e, v]) => (
                <div key={e}>
                  <dt className="text-sm text-tinta-2">{e}</dt>
                  <dd className="ancho text-2xl font-semibold">{v}</dd>
                </div>
              ))}
            </dl>
          </section>
        )}

        {r && !unDia && (
          <BarrasApiladas
            titulo="Piezas por día, por tipo de pieza"
            clases={clases}
            filas={r.dias.map((d) => ({
              clave: d.fecha,
              etiqueta: fechaCorta(fechaDeDia(d.fecha)),
              detalle: fecha(fechaDeDia(d.fecha)),
              total: d.total,
              por_clase: d.por_clase,
            }))}
          />
        )}
      </div>

      <section className="panel overflow-hidden" aria-label="Batches">
        <header className="flex items-baseline justify-between gap-3 border-b border-filete px-5 py-3">
          <h2 className="font-medium">
            {buscando ? `Batches que contienen "${f.q}"` : 'Batches del periodo'}
          </h2>
          {lista.data && <span className="text-sm text-tinta-2">{num(lista.data.total_filas)} batches</span>}
        </header>
        <div className={cn('overflow-x-auto transition-opacity', lista.isFetching && lista.isPlaceholderData && 'opacity-60')}>
          <table className="w-full text-sm">
            <thead className="text-left text-tinta-2">
              <tr className="border-b border-filete">
                <th className="px-5 py-2.5 font-medium">Batch</th>
                <th className="px-3 py-2.5 font-medium">Inicio</th>
                <th className="px-3 py-2.5 font-medium">Duración</th>
                {clases.map((c) => (
                  <th key={c.id} className="px-3 py-2.5 text-right font-medium whitespace-nowrap">
                    {c.nombre}
                  </th>
                ))}
                <th className="px-3 py-2.5 text-right font-medium">Total</th>
                <th className="px-5 py-2.5 font-medium">Estado</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-filete">
              {lista.data?.filas.map((b) => (
                <tr key={b.id} className="hover:bg-superficie-2">
                  <td className="px-5 py-2.5">
                    <Link to={`/batches/${b.id}`} className="ancho font-semibold hover:underline">
                      {b.codigo}
                    </Link>
                    {b.origen === 'demo' && (
                      <span className="ml-2 rounded bg-secondary px-1.5 py-0.5 text-xs text-tinta-2">Ejemplo</span>
                    )}
                  </td>
                  <td className="cifras px-3 py-2.5 whitespace-nowrap">
                    {fechaCorta(b.inicio)}, {hora(b.inicio)}
                  </td>
                  <td className="cifras px-3 py-2.5 whitespace-nowrap text-tinta-2">
                    {b.fin ? duracion(entre(b.inicio, b.fin)) : 'en curso'}
                  </td>
                  {clases.map((c) => (
                    <td key={c.id} className="cifras px-3 py-2.5 text-right">
                      {num(b.por_clase[c.id] ?? 0)}
                    </td>
                  ))}
                  <td className="cifras px-3 py-2.5 text-right font-semibold">{num(b.total)}</td>
                  <td className="px-5 py-2.5">
                    <EstadoSap estado={b.estado_sap} adaptador={b.adaptador_sap} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {lista.data && lista.data.filas.length === 0 && (
            <p className="px-5 py-10 text-center text-tinta-2">
              {buscando ? 'Ningún batch tiene ese código. Revisa el número o busca una parte.' : 'No hay batches en estas fechas.'}
            </p>
          )}
        </div>
        {lista.data && lista.data.total_filas > lista.data.por_pagina && (
          <footer className="flex items-center justify-end gap-2 border-t border-filete px-5 py-2.5 text-sm">
            <span className="mr-2 text-tinta-2">
              Página {f.pagina} de {Math.ceil(lista.data.total_filas / lista.data.por_pagina)}
            </span>
            <Button variant="outline" size="icon-sm" aria-label="Página anterior" disabled={f.pagina <= 1} onClick={() => f.cambiar({ pagina: String(f.pagina - 1) })}>
              <ChevronLeft />
            </Button>
            <Button
              variant="outline"
              size="icon-sm"
              aria-label="Página siguiente"
              disabled={f.pagina * lista.data.por_pagina >= lista.data.total_filas}
              onClick={() => f.cambiar({ pagina: String(f.pagina + 1) })}
            >
              <ChevronRight />
            </Button>
          </footer>
        )}
      </section>
    </div>
  )
}
