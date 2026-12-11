# Despliegue en planta

La plataforma se instala en una PC de la planta, en la red local, con Docker Compose.

## Hardware sugerido

- PC con GPU NVIDIA (por ejemplo, una RTX 4060 o superior) para correr el modelo en tiempo real.
  Como referencia, en una Mac con chip M5 el modelo v1 corre a 22–26 cuadros por segundo con video de 1280 × 720.
- Cámara IP cenital con salida RTSP, fija sobre la faja, con buena iluminación y sin reflejos.
- Red cableada entre la cámara y la PC.

## Instalación

```bash
gh repo clone Luis23345432/trozado-pollos-plataforma && cd trozado-pollos-plataforma
./scripts/preparar.sh             # .env con claves nuevas, modelo y faja simulada
docker compose --profile completo up -d --build
```

La web queda en `http://<ip-de-la-pc>:8080`. Para la GPU, instala NVIDIA Container Toolkit y
descomenta el bloque `deploy` del servicio `vision` en `docker-compose.yml`.

Después, en **Configuración → Cámara**, pon la fuente de la cámara
(`rtsp://usuario:clave@ip:554/stream`), reinicia el servicio (`docker compose restart vision`)
y ajusta la línea de conteo sobre la imagen real.

## Antes de producción

- Entrenar y validar el **modelo v2** con fotos y video de la faja real.
- Comparar el conteo contra un conteo manual en varios batches.
- Servir la web por HTTPS y poner `COOKIE_SEGURA=true`.
- Copias de seguridad diarias de PostgreSQL (`pg_dump`) fuera de la PC.
- Cambiar `SAP_ADAPTADOR` cuando el servicio de SAP esté listo.
