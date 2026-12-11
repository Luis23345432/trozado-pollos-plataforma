import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import type { Clase, EnVivo, ResumenBatch } from '@/lib/api'
import { useApp } from '@/lib/contexto'
import { duracion, entre, hora, MODOS, MOTIVOS, num, num1 } from '@/lib/formato'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

/** Cuenta que destella con el color de la pieza cada vez que sube. */
function Cuenta({ valor, color, className }: { valor: number; color: string; className?: string }) {
  const previo = useRef(valor)
  const [pulso, setPulso] = useState(0)
  useEffect(() => {
    if (valor > previo.current) setPulso((p) => p + 1)
    previo.current = valor
  }, [valor])
  return (
    <span
      key={pulso}
      className={`${pulso ? 'destello' : ''} rounded-md px-1.5 ${className ?? ''}`}
      style={{ ['--pieza' as string]: color }}
    >
      {num(valor)}
    </span>
  )
}

function FilaPieza({ clase, cantidad, total }: { clase: Clase; cantidad: number; total: number }) {
  const { color } = useApp()
  const c = color(clase.color)
  const parte = total ? cantidad / total : 0
  return (
    <li className="grid grid-cols-[6px_1fr_auto] items-center gap-x-3 py-2.5">
      <span className="h-full min-h-9 w-1.5 rounded-full" style={{ background: c }} aria-hidden />
      <div className="min-w-0">
        <div className="text-[1.05rem] font-medium">{clase.nombre}</div>
        <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-grilla" aria-hidden>
          <div className="h-full rounded-full transition-[width] duration-500" style={{ width: `${parte * 100}%`, background: c }} />
        </div>
      </div>
      <div className="text-right">
        <Cuenta valor={cantidad} color={c} className="ancho cifras text-[2rem] leading-none font-semibold" />
        <div className="cifras mt-1 pr-1.5 text-[0.8rem] text-tinta-2">{total ? `${Math.round(parte * 100)} %` : ''}</div>
      </div>
    </li>
  )
}

function Avance({ batch, ahora }: { batch: ResumenBatch; ahora: string }) {
  const p = batch.progreso
  if (!p) {
    return <p className="text-sm text-tinta-2">Abierto hace {duracion(entre(batch.inicio, ahora))}. Sin duración ni meta fijas.</p>
  }
  const lleno = Math.max(0, Math.min(1, p.valor))
  const texto =
    p.tipo === 'tiempo'
      ? lleno >= 1
        ? 'Tiempo cumplido, cerrando'
        : `Faltan ${duracion(p.objetivo - p.actual)}, cierra a las ${hora(p.fin_planificado)}`
      : `Faltan ${num(Math.max(p.objetivo - p.actual, 0))} de ${num(p.objetivo)} piezas`
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
        <span className="text-tinta-2">{texto}</span>
        <span className="cifras font-semibold">{Math.floor(lleno * 100)} %</span>
      </div>
      <div
        className="h-2.5 overflow-hidden rounded-full bg-grilla"
        role="progressbar"
        aria-valuenow={Math.floor(lleno * 100)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Avance del batch"
      >
        <div className="h-full rounded-full bg-tinta transition-[width] duration-700" style={{ width: `${lleno * 100}%` }} />
      </div>
    </div>
  )
}

function PollosEquivalentes({ valor, piezasPorPollo }: { valor: number; piezasPorPollo: number }) {
  return (
    <Tooltip>
      <TooltipTrigger className="flex w-full items-baseline justify-between border-t border-filete pt-3 text-left">
        <span className="text-tinta-2 underline decoration-dotted underline-offset-4">Pollos equivalentes</span>
        <span className="ancho cifras text-xl font-semibold">{num1(valor)}</span>
      </TooltipTrigger>
      <TooltipContent className="max-w-64">
        Piezas contadas divididas entre {piezasPorPollo} piezas por pollo. La pierna entera cuenta como dos piezas.
      </TooltipContent>
    </Tooltip>
  )
}

export function Tablero({ datos }: { datos: EnVivo }) {
  const { batch, clases } = datos
  if (!batch) return <SinBatch datos={datos} />
  return (
    <section className="panel flex flex-col gap-5 p-5" aria-label="Batch en proceso">
      <header className="flex flex-col gap-3">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-sm text-tinta-2">Batch en proceso</p>
            <Link to={`/batches/${batch.id}`} className="ancho text-[1.6rem] leading-tight font-semibold hover:underline">
              {batch.codigo}
            </Link>
          </div>
          <div className="text-right text-sm text-tinta-2">
            <div>{MODOS[batch.modo]}</div>
            <div>Desde las {hora(batch.inicio)}</div>
          </div>
        </div>
        <Avance batch={batch} ahora={datos.ahora} />
      </header>

      <div>
        <div className="ancho-max text-[clamp(4rem,7.2vw,7.5rem)] leading-[0.95] font-semibold tracking-tight">
          {num(batch.total)}
        </div>
        <p className="mt-1 text-tinta-2">piezas en este batch</p>
      </div>

      <ul className="-my-1 divide-y divide-filete">
        {clases.map((c) => (
          <FilaPieza key={c.id} clase={c} cantidad={batch.por_clase[c.id] ?? 0} total={batch.total} />
        ))}
      </ul>

      <PollosEquivalentes valor={batch.pollos_equivalentes} piezasPorPollo={datos.piezas_por_pollo} />
    </section>
  )
}

function SinBatch({ datos }: { datos: EnVivo }) {
  const { esAdmin } = useApp()
  const ultimo = datos.ultimo_batch
  const automatico = datos.config.abre_con_pieza
  return (
    <section className="panel flex flex-col gap-5 p-5" aria-label="Sin batch en proceso">
      <div>
        <p className="ancho text-[1.6rem] leading-tight font-semibold">Sin batch en proceso</p>
        <p className="mt-2 text-tinta-2">
          {automatico
            ? 'El próximo batch se abre solo cuando pase la siguiente pieza.'
            : datos.config.modo === 'horario'
              ? 'Fuera de turno. El batch se abre con la primera pieza del próximo turno.'
              : 'Un administrador debe abrir el batch desde Configuración.'}{' '}
          Las piezas que pasen mientras tanto se cuentan como piezas sin batch.
        </p>
        {esAdmin && !automatico && (
          <Link to="/configuracion" className="mt-3 inline-flex h-9 items-center rounded-md bg-tinta px-3 text-sm font-medium text-primary-foreground">
            Abrir batch
          </Link>
        )}
      </div>
      {ultimo && (
        <div className="border-t border-filete pt-4">
          <p className="text-sm text-tinta-2">Último batch</p>
          <Link to={`/batches/${ultimo.id}`} className="ancho text-lg font-semibold hover:underline">
            {ultimo.codigo}
          </Link>
          <p className="text-sm text-tinta-2">
            {num(ultimo.total)} piezas, cerrado {ultimo.fin ? `a las ${hora(ultimo.fin)}` : ''}{' '}
            {ultimo.motivo_cierre ? MOTIVOS[ultimo.motivo_cierre] : ''}
          </p>
        </div>
      )}
    </section>
  )
}
