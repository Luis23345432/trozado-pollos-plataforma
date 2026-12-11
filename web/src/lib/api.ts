// Cliente de la API y tipos de sus respuestas.

export class ErrorApi extends Error {
  estado: number
  constructor(estado: number, mensaje: string) {
    super(mensaje)
    this.estado = estado
  }
}

function mensajeDe(cuerpo: unknown, estado: number): string {
  const detalle = (cuerpo as { detail?: unknown } | null)?.detail
  if (typeof detalle === 'string') return detalle
  if (Array.isArray(detalle) && detalle.length) {
    const primero = detalle[0] as { msg?: string; loc?: string[] }
    const campo = primero.loc?.slice(-1)[0]
    return `${campo ? `${campo}: ` : ''}${primero.msg ?? 'Dato inválido'}`.replace('Value error, ', '')
  }
  if (estado === 0) return 'No hay conexión con el servidor.'
  return `El servidor respondió con un error (${estado}).`
}

export async function api<T>(ruta: string, opciones: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...resto } = opciones
  let r: Response
  try {
    r = await fetch(ruta, {
      ...resto,
      credentials: 'same-origin',
      headers: { ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}), ...headers },
      body: json !== undefined ? JSON.stringify(json) : resto.body,
    })
  } catch {
    throw new ErrorApi(0, mensajeDe(null, 0))
  }
  const texto = await r.text()
  const cuerpo = texto ? JSON.parse(texto) : null
  if (!r.ok) throw new ErrorApi(r.status, mensajeDe(cuerpo, r.status))
  return cuerpo as T
}

export function conParametros(ruta: string, params: Record<string, string | number | undefined | null>) {
  const q = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') q.set(k, String(v))
  const s = q.toString()
  return s ? `${ruta}?${s}` : ruta
}

// Tipos ---------------------------------------------------------------------------------------

export type Clase = { id: number; codigo: string; nombre: string; color: string; orden: number }
export type PorClase = Record<string, number>
export type Modo = 'manual' | 'duracion' | 'meta' | 'horario' | 'inactividad'

export type Progreso =
  | { tipo: 'piezas'; valor: number; actual: number; objetivo: number }
  | { tipo: 'tiempo'; valor: number; actual: number; objetivo: number; fin_planificado: string }

export type ResumenBatch = {
  id: number
  codigo: string
  estado: 'en_proceso' | 'cerrado'
  modo: Modo
  inicio: string
  fin: string | null
  fin_planificado: string | null
  meta_piezas: number | null
  total: number
  ultima_pieza: string | null
  motivo_cierre: string | null
  origen: 'planta' | 'demo'
  por_clase: PorClase
  pollos_equivalentes: number
  progreso: Progreso | null
}

export type EstadoCamara = {
  id: number
  nombre: string
  en_linea: boolean
  ultimo_latido: string | null
  fps: number | null
  fuente: string | null
  detector: string | null
  resolucion: [number, number] | null
  video_url: string | null
}

export type EnVivo = {
  ahora: string
  linea: { id: number; nombre: string }
  config: { modo: Modo; abre_con_pieza: boolean }
  clases: Clase[]
  batch: ResumenBatch | null
  ultimo_batch: ResumenBatch | null
  hoy: { fecha: string; total: number; sin_batch: number; por_clase: PorClase; pollos_equivalentes: number }
  ritmo: { piezas_min: number; serie: { t: string; piezas: number }[] }
  piezas_por_pollo: number
  modelo: { nombre: string; version: string; umbral: number } | null
  camaras: EstadoCamara[]
}

export type Linea = { id: number; nombre: string; camaras: number }
export type Usuario = { id: number; usuario: string; nombre: string; rol: 'operador' | 'supervisor' | 'admin' }

export type EstadoSap = 'en_proceso' | 'pendiente' | 'enviado' | 'error' | 'sin_envio'

export type FilaBatch = {
  id: number
  codigo: string
  linea: string
  linea_id: number
  estado: 'en_proceso' | 'cerrado'
  modo: Modo
  inicio: string
  fin: string | null
  total: number
  por_clase: PorClase
  motivo_cierre: string | null
  origen: 'planta' | 'demo'
  estado_sap: EstadoSap
  adaptador_sap: string | null
}

export type ListaBatches = { total_filas: number; pagina: number; por_pagina: number; filas: FilaBatch[] }

export type ResumenHistorico = {
  desde: string
  hasta: string
  clases: Clase[]
  total: number
  sin_batch: number
  por_clase: PorClase
  pollos_equivalentes: number
  batches: number
  dias_con_produccion: number
  dias: { fecha: string; total: number; por_clase: PorClase }[]
}

export type DetalleBatch = ResumenBatch & {
  linea: { id: number; nombre: string }
  motivo_apertura: string
  abierto_por: string | null
  cerrado_por: string | null
  notas: string | null
  clases: Clase[]
  materiales: Record<string, string | null>
  minutos_por_tramo: number
  serie: { t: string; por_clase: PorClase }[]
  envio_sap: {
    estado: 'pendiente' | 'enviado' | 'error'
    adaptador: string
    intentos: number
    ultimo_error: string | null
    proximo_intento: string
    enviado: string | null
    payload: Record<string, unknown>
    respuesta: Record<string, unknown> | null
  } | null
  historial: { ts: string; accion: string; usuario: string | null; detalle: Record<string, unknown> }[]
}

export type ConfigBatch = {
  linea_id: number
  modo: Modo
  duracion_min: number | null
  meta_piezas: number | null
  inactividad_min: number | null
  horarios: { inicio: string; fin: string }[]
  abrir_con_pieza: boolean
  id_modo: 'automatico' | 'manual'
  id_patron: string
  actualizado: string
  tokens: Record<string, string>
  ejemplo: string
}
