import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { EnVivo } from '@/lib/api'
import { formatoEje, hora, marcasEje, num, num1 } from '@/lib/formato'

type Punto = { t: string; piezas: number; enCurso: boolean }

function Ayuda({ active, payload }: { active?: boolean; payload?: { payload: Punto }[] }) {
  if (!active || !payload?.length) return null
  const p = payload[0].payload
  return (
    <div className="rounded-md border border-filete bg-superficie px-3 py-2 text-sm shadow-md">
      <div className="ancho cifras text-base font-semibold">{num(p.piezas)} piezas</div>
      <div className="text-tinta-2">
        {hora(p.t)}
        {p.enCurso ? ', minuto en curso' : ''}
      </div>
    </div>
  )
}

export function Ritmo({ ritmo }: { ritmo: EnVivo['ritmo'] }) {
  const datos: Punto[] = ritmo.serie.map((p, i) => ({ ...p, enCurso: i === ritmo.serie.length - 1 }))
  const marcas = marcasEje(Math.max(4, ...datos.map((d) => d.piezas)), 3)
  return (
    <figure className="panel flex min-w-0 flex-col p-4">
      <figcaption className="mb-2 flex items-baseline justify-between gap-3">
        <span className="font-medium">Piezas por minuto, últimos 30 minutos</span>
        <span className="text-sm text-tinta-2">
          Ritmo actual <span className="ancho cifras text-base font-semibold text-tinta">{num1(ritmo.piezas_min)}</span> por minuto
        </span>
      </figcaption>
      <div className="h-36">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={datos} margin={{ top: 4, right: 4, bottom: 0, left: -12 }} barCategoryGap={2}>
            <CartesianGrid vertical={false} stroke="var(--grilla)" />
            <XAxis
              dataKey="t"
              tickFormatter={(t) => hora(t)}
              interval={4}
              tick={{ fill: 'var(--tinta-2)', fontSize: 12 }}
              axisLine={{ stroke: 'var(--eje)' }}
              tickLine={false}
            />
            <YAxis
              ticks={marcas}
              domain={[0, marcas[marcas.length - 1]]}
              tickFormatter={formatoEje(marcas)}
              tick={{ fill: 'var(--tinta-2)', fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              width={40}
            />
            <Tooltip content={<Ayuda />} cursor={{ fill: 'var(--superficie-2)' }} isAnimationActive={false} />
            <Bar dataKey="piezas" maxBarSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false}>
              {datos.map((d) => (
                <Cell key={d.t} fill="var(--tinta-3)" fillOpacity={d.enCurso ? 0.4 : 0.85} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </figure>
  )
}
