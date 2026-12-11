const LOCAL = 'es-PE'
export const ZONA = 'America/Lima'

const entero = new Intl.NumberFormat(LOCAL, { maximumFractionDigits: 0 })
const decimal = new Intl.NumberFormat(LOCAL, { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const compacto = new Intl.NumberFormat(LOCAL, { notation: 'compact', maximumFractionDigits: 1 })

export const num = (n: number | null | undefined) => (n == null ? '—' : entero.format(n))
export const num1 = (n: number | null | undefined) => (n == null ? '—' : decimal.format(n))
export const numCorto = (n: number) => (Math.abs(n) >= 10_000 ? compacto.format(n) : entero.format(n))
export const pct = (v: number) => `${Math.round(v * 100)} %`

function fmt(iso: string | Date, opciones: Intl.DateTimeFormatOptions) {
  return new Intl.DateTimeFormat(LOCAL, { timeZone: ZONA, ...opciones }).format(new Date(iso))
}
export const hora = (iso: string | Date) => fmt(iso, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
export const horaSeg = (iso: string | Date) =>
  fmt(iso, { hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' })
export const fecha = (iso: string | Date) => fmt(iso, { day: 'numeric', month: 'short', year: 'numeric' })
export const fechaCorta = (iso: string | Date) => fmt(iso, { day: 'numeric', month: 'short' })
export const fechaHora = (iso: string | Date) =>
  fmt(iso, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
export const diaSemana = (iso: string | Date) => fmt(iso, { weekday: 'long', day: 'numeric', month: 'long' })

/** Fecha "YYYY-MM-DD" de un día local de la planta (sin convertir zona). */
export const fechaDeDia = (dia: string) => {
  const [a, m, d] = dia.split('-').map(Number)
  return new Date(Date.UTC(a, m - 1, d, 12))
}

export function duracion(segundos: number) {
  const s = Math.max(0, Math.round(segundos))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  if (h) return `${h} h ${m.toString().padStart(2, '0')} min`
  if (m) return `${m} min`
  return `${s} s`
}

export const entre = (a: string, b: string | Date) => (new Date(b).getTime() - new Date(a).getTime()) / 1000

/** Hoy en la zona de la planta, como "YYYY-MM-DD". */
export function hoyPlanta(desplazamientoDias = 0) {
  const d = new Date(Date.now() + desplazamientoDias * 86_400_000)
  return new Intl.DateTimeFormat('en-CA', { timeZone: ZONA }).format(d)
}

export const MODOS: Record<string, string> = {
  manual: 'Manual',
  duracion: 'Por duración',
  meta: 'Por meta de piezas',
  horario: 'Por turnos',
  inactividad: 'Por pausa en la faja',
}

export const MOTIVOS: Record<string, string> = {
  manual: 'a mano',
  automatico: 'automáticamente',
  duracion: 'al cumplir su duración',
  meta: 'al llegar a la meta',
  horario: 'al terminar el turno',
  inactividad: 'por pausa en la faja',
  demo: 'datos de ejemplo',
}

/** Marcas redondas para un eje que empieza en 0 (1, 2, 2.5 o 5 por potencia de 10). */
export function marcasEje(maximo: number, cantidad = 4): number[] {
  if (!(maximo > 0)) return [0, 1]
  const bruto = maximo / cantidad
  const potencia = 10 ** Math.floor(Math.log10(bruto))
  const paso = [1, 2, 2.5, 5, 10].map((m) => m * potencia).find((p) => p >= bruto) ?? 10 * potencia
  const marcas = []
  for (let v = 0; v < maximo + paso; v += paso) marcas.push(Math.round(v * 1000) / 1000)
  return marcas
}

/** Formato de las marcas de un eje: todas compactas si el eje llega a 10 000. */
export function formatoEje(marcas: number[]) {
  const compactas = marcas[marcas.length - 1] >= 10_000
  return (v: number) => (compactas ? compacto.format(v) : entero.format(v))
}
