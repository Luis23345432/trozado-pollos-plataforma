import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Linea, type Usuario } from './api'
import { colorPieza, useTema, type Tema } from './tema'

type Valor = {
  tema: Tema
  setTema: (t: Tema) => void
  oscuro: boolean
  color: (hex: string) => string
  lineas: Linea[]
  lineaId: number
  setLineaId: (id: number) => void
  usuario: Usuario | null
  esAdmin: boolean
  cargandoSesion: boolean
  salir: () => Promise<void>
}

const Contexto = createContext<Valor | null>(null)

export function ProveedorApp({ children }: { children: ReactNode }) {
  const { tema, setTema, oscuro } = useTema()
  const qc = useQueryClient()
  const lineas = useQuery({ queryKey: ['lineas'], queryFn: () => api<Linea[]>('/api/lineas') })
  const sesion = useQuery({ queryKey: ['sesion'], queryFn: () => api<Usuario | null>('/api/auth/yo') })
  const [lineaId, setLineaIdEstado] = useState<number>(() => Number(localStorage.getItem('linea')) || 0)

  useEffect(() => {
    const ids = lineas.data?.map((l) => l.id) ?? []
    if (ids.length && !ids.includes(lineaId)) setLineaIdEstado(ids[0])
  }, [lineas.data, lineaId])

  const setLineaId = (id: number) => {
    localStorage.setItem('linea', String(id))
    setLineaIdEstado(id)
  }

  const valor: Valor = {
    tema,
    setTema,
    oscuro,
    color: (hex) => colorPieza(hex, oscuro),
    lineas: lineas.data ?? [],
    lineaId,
    setLineaId,
    usuario: sesion.data ?? null,
    esAdmin: sesion.data?.rol === 'admin',
    cargandoSesion: sesion.isLoading,
    salir: async () => {
      await api('/api/auth/salir', { method: 'POST' })
      qc.setQueryData(['sesion'], null)
    },
  }
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>
}

export function useApp() {
  const v = useContext(Contexto)
  if (!v) throw new Error('useApp fuera de ProveedorApp')
  return v
}
