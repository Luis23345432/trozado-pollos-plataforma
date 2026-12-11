# Desarrollo local

Cómo correr la plataforma completa en una laptop, sin cámara, con la faja simulada.

## Requisitos

- Docker (para PostgreSQL)
- [uv](https://docs.astral.sh/uv/) (instala Python 3.12 si no lo tienes)
- Node.js 22 o superior

## 1. Configuración

```bash
./scripts/preparar.sh
```

Crea `.env` con claves aleatorias, descarga el modelo v1 y las fotos de la faja simulada. Si
prefieres hacerlo a mano:

```bash
cp .env.example .env
```

Cambia en `.env` las claves (`POSTGRES_PASSWORD`, `SECRET_KEY`, `VISION_TOKEN`, `ADMIN_CLAVE`).
`DATABASE_URL` debe llevar la misma contraseña que `POSTGRES_PASSWORD`. Para generar una clave:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

## 2. Base de datos y API

```bash
docker compose up -d db
cd api
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

Al arrancar por primera vez, la API crea la línea 1, su cámara, las cinco piezas, el modelo v1 y
el usuario administrador (`ADMIN_USUARIO` / `ADMIN_CLAVE`). La documentación interactiva de la
API queda en http://localhost:8000/docs.

## 3. Modelo y faja simulada

Si corriste `preparar.sh`, ya están. Si no, el servicio de visión necesita:

- **Los pesos del modelo.** Descarga `best.pt` del
  [Release v1](https://github.com/Luis23345432/trozado-pollos/releases/tag/v1) y déjalo en
  `vision/recursos/modelos/best.pt`.
- **Fotos para la faja simulada.** Mientras no haya video de la planta, la faja simulada hace
  pasar las fotos del split de prueba del dataset (`images/test` y su carpeta `labels/test`) de
  izquierda a derecha, como piezas sobre una faja. El dataset se arma con los scripts del
  [repo del modelo](https://github.com/Luis23345432/trozado-pollos/blob/main/docs/replicar.md).
  Pon la ruta de `images/test` en `FAJA_DIR`. También están empaquetadas en el release
  `recursos-v1` de este repositorio.

```bash
cd vision
uv sync --extra yolo      # instala Ultralytics y PyTorch
uv run python -m vision
```

Sin el modelo, el detector `etiquetas` usa las cajas del dataset en lugar de las detecciones
(sirve para probar la plataforma sin PyTorch): `uv sync` sin `--extra yolo` y `DETECTOR=etiquetas`.

Para usar un video o una cámara, pon `FUENTE` en `.env` (o la fuente de la cámara en
Configuración): una ruta de video, `rtsp://usuario:clave@ip:554/stream` o `0` para la webcam.

## 4. Web

```bash
cd web
npm install
npm run dev
```

Abre http://localhost:5173. El servidor de desarrollo redirige `/api` a la API y `/video` al
servicio de visión.

## Datos de ejemplo

Para ver el histórico con datos, genera batches de días anteriores. Quedan marcados como
"Ejemplo" y con código `DEMO-…`, así no se confunden con datos de planta:

```bash
cd api
uv run python -m app.cli datos-demo --dias 30
uv run python -m app.cli borrar-demo           # para quitarlos
```

Otros comandos:

```bash
uv run python -m app.cli crear-usuario jperez "Juan Pérez" --rol supervisor
uv run python -m app.cli recalcular-diario      # rehace los totales por día
```

## Pruebas

```bash
# API: usa una base aparte, trozado_test
docker compose exec db psql -U trozado -d trozado -c "CREATE DATABASE trozado_test"
cd api && uv run pytest

# Conteo por cruce de línea
cd vision && uv run pytest

# Web: tipos y lint
cd web && npx tsc -b && npm run lint
```

## Cambios en la base de datos

Después de cambiar `api/app/modelos.py`:

```bash
cd api
uv run alembic revision --autogenerate -m "describe el cambio"
uv run alembic upgrade head
```

Revisa el archivo generado antes de aplicarlo. Las particiones mensuales de `conteo_evento` no
pasan por Alembic: las crea la API.
