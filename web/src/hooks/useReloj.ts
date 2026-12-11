import { useEffect, useState } from 'react'

export function useReloj(intervalo = 1000) {
  const [ahora, setAhora] = useState(() => new Date())
  useEffect(() => {
    const t = window.setInterval(() => setAhora(new Date()), intervalo)
    return () => window.clearInterval(t)
  }, [intervalo])
  return ahora
}
