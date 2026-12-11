import { useEffect, useRef, useState } from 'react'
import type { EnVivo } from '@/lib/api'

export type Conexion = 'conectando' | 'en_linea' | 'sin_conexion'

/** Estado en vivo de una línea por WebSocket, con reconexión automática. */
export function useEnVivo(lineaId: number) {
  const [datos, setDatos] = useState<EnVivo | null>(null)
  const [conexion, setConexion] = useState<Conexion>('conectando')
  const intento = useRef(0)

  useEffect(() => {
    if (!lineaId) return
    let ws: WebSocket | null = null
    let temporizador: number | undefined
    let activo = true
    setDatos(null)

    const conectar = () => {
      const protocolo = location.protocol === 'https:' ? 'wss' : 'ws'
      ws = new WebSocket(`${protocolo}://${location.host}/api/ws/en-vivo/${lineaId}`)
      ws.onopen = () => {
        intento.current = 0
        setConexion('en_linea')
      }
      ws.onmessage = (e) => {
        const d = JSON.parse(e.data)
        if (!d.error) setDatos(d)
      }
      ws.onclose = () => {
        if (!activo) return
        setConexion('sin_conexion')
        const espera = Math.min(1000 * 2 ** intento.current++, 10_000)
        temporizador = window.setTimeout(conectar, espera)
      }
    }
    conectar()
    return () => {
      activo = false
      window.clearTimeout(temporizador)
      ws?.close()
    }
  }, [lineaId])

  return { datos, conexion }
}
