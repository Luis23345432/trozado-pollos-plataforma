import { useSearchParams } from 'react-router'
import { useApp } from '@/lib/contexto'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ConfigBatches } from '@/components/config/ConfigBatches'
import { ConfigPiezas } from '@/components/config/ConfigPiezas'
import { ConfigCamara } from '@/components/config/ConfigCamara'
import { ConfigModelo } from '@/components/config/ConfigModelo'
import { ConfigUsuarios } from '@/components/config/ConfigUsuarios'
import { ConfigActividad } from '@/components/config/ConfigActividad'

const PESTANAS = [
  { valor: 'batches', texto: 'Batches', C: ConfigBatches },
  { valor: 'piezas', texto: 'Piezas y SAP', C: ConfigPiezas },
  { valor: 'camara', texto: 'Cámara', C: ConfigCamara },
  { valor: 'modelo', texto: 'Modelo', C: ConfigModelo },
  { valor: 'usuarios', texto: 'Usuarios', C: ConfigUsuarios },
  { valor: 'actividad', texto: 'Actividad', C: ConfigActividad },
]

export function Configuracion() {
  const { lineas, lineaId } = useApp()
  const [p, setP] = useSearchParams()
  const actual = p.get('seccion') ?? 'batches'
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-4">
      <header>
        <h1 className="ancho-max text-[1.9rem] font-semibold tracking-tight">Configuración</h1>
        <p className="text-tinta-2">Cambios para {lineas.find((l) => l.id === lineaId)?.nombre ?? 'la línea'}. Cada cambio queda registrado en Actividad.</p>
      </header>
      <Tabs value={actual} onValueChange={(v) => setP({ seccion: String(v) }, { replace: true })}>
        <TabsList className="mb-2">
          {PESTANAS.map((t) => (
            <TabsTrigger key={t.valor} value={t.valor} className="px-3">
              {t.texto}
            </TabsTrigger>
          ))}
        </TabsList>
        {PESTANAS.map(({ valor, C }) => (
          <TabsContent key={valor} value={valor}>
            <C />
          </TabsContent>
        ))}
      </Tabs>
    </div>
  )
}
