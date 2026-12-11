import { useApp } from '@/lib/contexto'
import { diaSemana, num, num1 } from '@/lib/formato'
import { useEnVivo } from '@/hooks/useEnVivo'
import { Video } from '@/components/vivo/Video'
import { Tablero } from '@/components/vivo/Tablero'
import { Ritmo } from '@/components/vivo/Ritmo'
import type { EnVivo as Datos } from '@/lib/api'

function Hoy({ datos }: { datos: Datos }) {
  const { hoy } = datos
  const cifras = [
    { etiqueta: 'Piezas hoy', valor: num(hoy.total) },
    { etiqueta: 'Pollos equivalentes hoy', valor: num1(hoy.pollos_equivalentes) },
    { etiqueta: 'Piezas sin batch hoy', valor: num(hoy.sin_batch) },
  ]
  return (
    <section className="panel flex flex-col p-4" aria-label="Resumen de hoy">
      <p className="mb-1 font-medium first-letter:uppercase">{diaSemana(hoy.fecha + 'T12:00:00Z')}</p>
      <dl className="flex flex-1 flex-col justify-around divide-y divide-filete">
        {cifras.map((c) => (
          <div key={c.etiqueta} className="flex items-baseline justify-between gap-3 py-2">
            <dt className="text-tinta-2">{c.etiqueta}</dt>
            <dd className="ancho cifras text-[1.5rem] leading-tight font-semibold">{c.valor}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function Estado({ datos, conexion }: { datos: Datos; conexion: string }) {
  const camara = datos.camaras[0]
  return (
    <p className="text-sm text-tinta-2">
      {conexion !== 'en_linea' && <span className="mr-3 font-medium text-critico">Reconectando con el servidor…</span>}
      {datos.modelo && (
        <>
          Modelo {datos.modelo.nombre} {datos.modelo.version}, umbral {datos.modelo.umbral.toFixed(2)}.{' '}
        </>
      )}
      {camara?.detector === 'etiquetas' && 'Detector de prueba: usa las etiquetas del dataset en lugar del modelo. '}
      {camara && !camara.en_linea && 'La cámara no responde. '}
    </p>
  )
}

export function EnVivo() {
  const { lineaId } = useApp()
  const { datos, conexion } = useEnVivo(lineaId)

  if (!datos) {
    return (
      <div className="grid h-[60vh] place-items-center text-tinta-2">
        {conexion === 'sin_conexion' ? 'No hay conexión con el servidor. Reintentando…' : 'Cargando…'}
      </div>
    )
  }

  return (
    // En pantalla ancha: video y gráficas a la izquierda, tablero a la derecha.
    // En móvil: video, tablero y luego el resto.
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(360px,440px)] lg:grid-rows-[auto_auto_1fr]">
      <div className="min-w-0 lg:col-start-1 lg:row-start-1">
        <Video camara={datos.camaras[0]} />
      </div>
      <div className="lg:sticky lg:top-[4.75rem] lg:col-start-2 lg:row-span-3 lg:row-start-1 lg:self-start">
        <Tablero datos={datos} />
      </div>
      <div className="grid min-w-0 gap-4 lg:col-start-1 lg:row-start-2 lg:grid-cols-[minmax(0,1fr)_minmax(220px,0.5fr)]">
        <Ritmo ritmo={datos.ritmo} />
        <Hoy datos={datos} />
      </div>
      <div className="lg:col-start-1 lg:row-start-3">
        <Estado datos={datos} conexion={conexion} />
      </div>
    </div>
  )
}
