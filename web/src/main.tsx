import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { TooltipProvider } from '@/components/ui/tooltip'
import { Toaster } from '@/components/ui/sonner'
import { ProveedorApp, useApp } from '@/lib/contexto'
import { aplicarTema, type Tema } from '@/lib/tema'
import { Marco } from '@/components/Marco'
import { ErrorPantalla } from '@/components/ErrorPantalla'
import { EnVivo } from '@/paginas/EnVivo'
import { Historico } from '@/paginas/Historico'
import { DetalleBatch } from '@/paginas/DetalleBatch'
import { Configuracion } from '@/paginas/Configuracion'
import { Ingresar } from '@/paginas/Ingresar'
import './index.css'

aplicarTema((localStorage.getItem('tema') as Tema) || 'sistema')

const cliente = new QueryClient({
  defaultOptions: { queries: { staleTime: 15_000, refetchOnWindowFocus: false, retry: 1 } },
})

function SoloAdmin({ children }: { children: React.ReactNode }) {
  const { esAdmin, cargandoSesion } = useApp()
  if (cargandoSesion) return null
  return esAdmin ? children : <Navigate to="/ingresar?volver=/configuracion" replace />
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorPantalla>
      <QueryClientProvider client={cliente}>
        <BrowserRouter>
          <ProveedorApp>
            <TooltipProvider>
              <Routes>
                <Route element={<Marco />}>
                  <Route index element={<EnVivo />} />
                  <Route path="historico" element={<Historico />} />
                  <Route path="batches/:id" element={<DetalleBatch />} />
                  <Route
                    path="configuracion"
                    element={
                      <SoloAdmin>
                        <Configuracion />
                      </SoloAdmin>
                    }
                  />
                </Route>
                <Route path="ingresar" element={<Ingresar />} />
              </Routes>
              <Toaster position="bottom-right" />
            </TooltipProvider>
          </ProveedorApp>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorPantalla>
  </StrictMode>,
)
