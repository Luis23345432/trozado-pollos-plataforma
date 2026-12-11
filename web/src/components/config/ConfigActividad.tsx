import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { fechaHora } from '@/lib/formato'
import { Seccion } from './ConfigBatches'

type Registro = { ts: string; usuario: string; accion: string; entidad: string; entidad_id: string | null; detalle: Record<string, unknown> }

const ACCIONES: Record<string, string> = {
  ingresar: 'Ingresó',
  abrir_batch: 'Abrió un batch',
  cerrar_batch: 'Cerró un batch',
  editar_batch: 'Editó un batch',
  reenviar_sap: 'Reenvió un batch a SAP',
  configurar_batch: 'Cambió la configuración de batches',
  configurar_piezas: 'Cambió las piezas',
  configurar_camara: 'Cambió la cámara',
  configurar_modelo: 'Cambió el umbral del modelo',
  crear_usuario: 'Creó un usuario',
  editar_usuario: 'Editó un usuario',
}

export function ConfigActividad() {
  const q = useQuery({ queryKey: ['admin-auditoria'], queryFn: () => api<Registro[]>('/api/admin/auditoria?limite=200'), refetchInterval: 10000 })
  return (
    <Seccion titulo="Actividad" texto="Últimos 200 cambios. El sistema registra también los batches que abre y cierra solo.">
      <ol className="divide-y divide-filete text-sm">
        {q.data?.map((r, i) => (
          <li key={i} className="flex gap-4 py-2">
            <span className="cifras w-32 shrink-0 text-tinta-2">{fechaHora(r.ts)}</span>
            <span className="w-36 shrink-0 font-medium">{r.usuario}</span>
            <span>
              {ACCIONES[r.accion] ?? r.accion}
              {typeof r.detalle.codigo === 'string' && <span className="ancho ml-1 font-semibold">{r.detalle.codigo}</span>}
              {typeof r.detalle.motivo === 'string' && r.detalle.motivo !== 'manual' && <span className="text-tinta-2"> ({r.detalle.motivo})</span>}
            </span>
          </li>
        ))}
      </ol>
    </Seccion>
  )
}
