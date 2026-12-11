import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const api = process.env.API_URL ?? 'http://localhost:8000'
const vision = process.env.VISION_URL ?? 'http://localhost:8001'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, './src') } },
  server: {
    port: 5173,
    proxy: {
      '/api/ws': { target: api.replace(/^http/, 'ws'), ws: true },
      '/api': api,
      // Video MJPEG del servicio de visión (en producción lo sirve nginx en la misma ruta).
      '/video': { target: vision, rewrite: (p) => p.replace(/^\/video/, '') },
    },
  },
})
