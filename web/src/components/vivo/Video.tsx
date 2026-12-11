import { useEffect, useState } from 'react'
import { VideoOff } from 'lucide-react'
import type { EstadoCamara } from '@/lib/api'
import { num1 } from '@/lib/formato'

export function Video({ camara }: { camara: EstadoCamara | undefined }) {
  const [fallo, setFallo] = useState(false)
  const [intento, setIntento] = useState(0)
  const url = camara?.en_linea ? camara.video_url : null

  // Si el video se corta, reintenta cada 3 s mientras la cámara siga en línea.
  useEffect(() => {
    if (!fallo || !url) return
    const t = window.setTimeout(() => {
      setFallo(false)
      setIntento((n) => n + 1)
    }, 3000)
    return () => window.clearTimeout(t)
  }, [fallo, url])

  const simulada = camara?.fuente === 'faja simulada'

  return (
    <figure className="relative overflow-hidden rounded-xl bg-faja">
      <div className="aspect-video w-full">
        {url && !fallo ? (
          <img
            key={intento}
            src={`${url}${url.includes('?') ? '&' : '?'}i=${intento}`}
            alt={`Video de ${camara?.nombre} con las piezas detectadas`}
            className="h-full w-full object-contain"
            onError={() => setFallo(true)}
          />
        ) : (
          <div className="grid h-full place-items-center p-8 text-center text-[#aeb8c0]">
            <div className="max-w-sm">
              <VideoOff className="mx-auto mb-3 size-8 opacity-70" />
              <p className="font-medium text-white">Sin video de la cámara</p>
              <p className="mt-1 text-sm">
                El servicio de visión no está enviando señal. El conteo se reanuda cuando vuelva.
              </p>
            </div>
          </div>
        )}
      </div>
      {camara && (
        <figcaption className="absolute top-3 left-3 flex items-center gap-2 text-[0.8rem] font-medium">
          <span className="flex items-center gap-1.5 rounded-md bg-black/55 px-2 py-1 text-white backdrop-blur-sm">
            <span
              className={`size-2 rounded-full ${camara.en_linea ? 'bg-bien' : 'bg-critico'}`}
              aria-hidden
            />
            {camara.nombre}
            {camara.en_linea && camara.fps != null && <span className="text-white/70">{num1(camara.fps)} fps</span>}
          </span>
          {simulada && (
            <span className="rounded-md bg-aviso px-2 py-1 text-[#0b0b0b]">Faja simulada con fotos de prueba</span>
          )}
        </figcaption>
      )}
    </figure>
  )
}
