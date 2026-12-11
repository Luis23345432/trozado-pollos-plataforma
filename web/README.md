# Web

Pantallas de la plataforma: En vivo, Histórico, Detalle de batch y Configuración.
React 19, TypeScript, Vite, Tailwind CSS 4, shadcn/ui (Base UI), TanStack Query y Recharts.

```bash
npm install
npm run dev      # http://localhost:5173, redirige /api y /video
npm run build    # compila en dist/
npm run lint
```

| Carpeta | Contenido |
|---|---|
| `src/paginas/` | Una página por ruta |
| `src/components/vivo/` | Video, tablero de conteo y ritmo |
| `src/components/historico/` | Gráfica de columnas apiladas por pieza |
| `src/components/config/` | Pestañas de Configuración |
| `src/components/ui/` | Componentes base de shadcn/ui |
| `src/lib/` | Cliente de la API, formatos, tema y contexto |

Colores, tipografía y tamaños están en `src/index.css`. Los colores de las piezas siguen la
paleta validada de las gráficas del modelo; en tema oscuro se usa el paso oscuro de cada matiz.
