import { useEffect, useState } from 'react'

export type Tema = 'claro' | 'oscuro' | 'sistema'
const CLAVE = 'tema'

// Mismo matiz de cada pieza, con el paso que corresponde al fondo oscuro (validado con dataviz).
const OSCURO: Record<string, string> = {
  '#257de0': '#338ced',
  '#f47230': '#e76624',
  '#00b894': '#00a888',
  '#f2a600': '#d28e05',
  '#ee7fac': '#e24d8b',
  '#008a17': '#0aac23',
  '#6a4ce2': '#9887ef',
  '#ec4647': '#eb6263',
}

function esOscuro(t: Tema) {
  return t === 'oscuro' || (t === 'sistema' && matchMedia('(prefers-color-scheme: dark)').matches)
}

export function aplicarTema(t: Tema) {
  document.documentElement.classList.toggle('dark', esOscuro(t))
}

export function useTema() {
  const [tema, setTema] = useState<Tema>(() => (localStorage.getItem(CLAVE) as Tema) || 'sistema')
  const [oscuro, setOscuro] = useState(() => esOscuro(tema))
  useEffect(() => {
    localStorage.setItem(CLAVE, tema)
    aplicarTema(tema)
    setOscuro(esOscuro(tema))
    const mq = matchMedia('(prefers-color-scheme: dark)')
    const cambio = () => {
      aplicarTema(tema)
      setOscuro(esOscuro(tema))
    }
    mq.addEventListener('change', cambio)
    return () => mq.removeEventListener('change', cambio)
  }, [tema])
  return { tema, setTema, oscuro }
}

export function colorPieza(color: string, oscuro: boolean) {
  return oscuro ? (OSCURO[color.toLowerCase()] ?? color) : color
}
