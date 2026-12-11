import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Clase, PorClase } from '@/lib/api'
import { useApp } from '@/lib/contexto'
import { formatoEje, marcasEje, num } from '@/lib/formato'

type Fila = { clave: string; etiqueta: string; detalle: string; total: number; por_clase: PorClase }

/**
 * Columnas apiladas por tipo de pieza. Sigue las reglas de dataviz: columnas de 24 px como
 * máximo, 2 px de separación entre segmentos, borde redondeado solo arriba del segmento
 * superior, leyenda siempre visible y vista de tabla.
 */
export function BarrasApiladas({
  titulo,
  filas,
  clases,
  alto = 280,
  intervalo,
}: {
  titulo: string
  filas: Fila[]
  clases: Clase[]
  alto?: number
  intervalo?: number
}) {
  const { color } = useApp()
  const [tabla, setTabla] = useState(false)
  const marcas = marcasEje(Math.max(0, ...filas.map((f) => f.total)))
  const datos = filas.map((f) => ({
    ...f,
    ...Object.fromEntries(clases.map((c) => [`c${c.id}`, f.por_clase[c.id] ?? 0])),
  }))

  function forma(clase: Clase) {
    return (props: { x?: number; y?: number; width?: number; height?: number; payload?: Fila }) => {
      const { x = 0, y = 0, width = 0, payload } = props
      let { height = 0 } = props
      if (!payload || height <= 0) return <g />
      const superior = [...clases].reverse().find((c) => (payload.por_clase[c.id] ?? 0) > 0)
      const esSuperior = superior?.id === clase.id
      const fill = color(clase.color)
      let yy = y
      if (!esSuperior) {
        yy += Math.min(2, height / 2)
        height -= Math.min(2, height / 2)
      }
      const r = esSuperior ? Math.min(4, height, width / 2) : 0
      const d = `M${x},${yy + height} V${yy + r} Q${x},${yy} ${x + r},${yy} H${x + width - r} Q${x + width},${yy} ${x + width},${yy + r} V${yy + height} Z`
      return <path d={d} fill={fill} />
    }
  }

  return (
    <figure className="panel p-4">
      <figcaption className="mb-3 flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <span className="font-medium">{titulo}</span>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-tinta-2">
          {clases.map((c) => (
            <span key={c.id} className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-[3px]" style={{ background: color(c.color) }} aria-hidden />
              {c.nombre}
            </span>
          ))}
          <button
            type="button"
            onClick={() => setTabla((t) => !t)}
            className="ml-2 rounded-md px-2 py-1 font-medium text-tinta underline-offset-4 hover:underline"
          >
            {tabla ? 'Ver gráfica' : 'Ver como tabla'}
          </button>
        </div>
      </figcaption>

      {tabla ? (
        <div className="max-h-[420px] overflow-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-superficie text-left text-tinta-2">
              <tr>
                <th className="py-2 pr-4 font-medium">Periodo</th>
                {clases.map((c) => (
                  <th key={c.id} className="py-2 pr-4 text-right font-medium">
                    {c.nombre}
                  </th>
                ))}
                <th className="py-2 text-right font-medium">Total</th>
              </tr>
            </thead>
            <tbody className="cifras divide-y divide-filete">
              {filas.map((f) => (
                <tr key={f.clave}>
                  <td className="py-1.5 pr-4">{f.detalle}</td>
                  {clases.map((c) => (
                    <td key={c.id} className="py-1.5 pr-4 text-right">
                      {num(f.por_clase[c.id] ?? 0)}
                    </td>
                  ))}
                  <td className="py-1.5 text-right font-semibold">{num(f.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div style={{ height: alto }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={datos} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--grilla)" />
              <XAxis
                dataKey="etiqueta"
                interval={intervalo ?? 'preserveStartEnd'}
                tick={{ fill: 'var(--tinta-2)', fontSize: 12 }}
                axisLine={{ stroke: 'var(--eje)' }}
                tickLine={false}
                minTickGap={12}
              />
              <YAxis
                ticks={marcas}
                domain={[0, marcas[marcas.length - 1]]}
                tickFormatter={formatoEje(marcas)}
                tick={{ fill: 'var(--tinta-2)', fontSize: 12 }}
                axisLine={false}
                tickLine={false}
                width={52}
              />
              <Tooltip content={<Ayuda clases={clases} />} cursor={{ fill: 'var(--superficie-2)' }} isAnimationActive={false} />
              {clases.map((c) => (
                <Bar key={c.id} dataKey={`c${c.id}`} stackId="p" maxBarSize={24} shape={forma(c)} isAnimationActive={false} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </figure>
  )
}

function Ayuda({ active, payload, clases }: { active?: boolean; payload?: { payload: Fila }[]; clases: Clase[] }) {
  const { color } = useApp()
  if (!active || !payload?.length) return null
  const f = payload[0].payload
  return (
    <div className="min-w-48 rounded-md border border-filete bg-superficie px-3 py-2 text-sm shadow-md">
      <div className="mb-1 text-tinta-2">{f.detalle}</div>
      <div className="ancho cifras mb-1.5 text-base font-semibold">{num(f.total)} piezas</div>
      <ul className="space-y-0.5">
        {[...clases].reverse().map((c) => (
          <li key={c.id} className="flex items-center gap-2">
            <span className="h-0.5 w-3 rounded" style={{ background: color(c.color) }} aria-hidden />
            <span className="cifras w-14 text-right font-semibold">{num(f.por_clase[c.id] ?? 0)}</span>
            <span className="text-tinta-2">{c.nombre}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
