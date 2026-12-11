import { CircleCheck, CircleDashed, CircleAlert, Clock, MinusCircle } from 'lucide-react'
import type { EstadoSap as Estado } from '@/lib/api'

const ESTADOS: Record<Estado, { texto: string; Icono: typeof Clock; clase: string }> = {
  en_proceso: { texto: 'En proceso', Icono: CircleDashed, clase: 'text-tinta-2' },
  pendiente: { texto: 'Por enviar a SAP', Icono: Clock, clase: 'text-tinta-2' },
  enviado: { texto: 'Enviado a SAP', Icono: CircleCheck, clase: 'text-bien-texto' },
  error: { texto: 'Error al enviar', Icono: CircleAlert, clase: 'text-critico' },
  sin_envio: { texto: 'Sin envío', Icono: MinusCircle, clase: 'text-tinta-3' },
}

/** El adaptador "archivo" solo escribe un JSON: no se dice "enviado a SAP" hasta que exista el real. */
export function EstadoSap({ estado, adaptador }: { estado: Estado; adaptador?: string | null }) {
  const { Icono, clase } = ESTADOS[estado]
  let { texto } = ESTADOS[estado]
  if (estado === 'enviado' && adaptador === 'archivo') texto = 'Exportado a JSON'
  if (estado === 'enviado' && adaptador === 'demo') texto = 'Enviado (ejemplo)'
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap ${clase}`}>
      <Icono className="size-4 shrink-0" aria-hidden />
      <span className="text-tinta">{texto}</span>
    </span>
  )
}

export const OPCIONES_SAP: { valor: Estado; texto: string }[] = (Object.keys(ESTADOS) as Estado[]).map((valor) => ({
  valor,
  texto: ESTADOS[valor].texto,
}))
