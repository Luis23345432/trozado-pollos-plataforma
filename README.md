# Plataforma de conteo de piezas de pollo

Aplicación web que muestra en vivo lo que cuenta la cámara de la faja de trozado: el video con
cada pieza detectada y seguida, el conteo total y por tipo de pieza, separado por batch. Guarda
todo en PostgreSQL para consultar el histórico y enviarlo a SAP.

El modelo de detección (YOLO26s, cinco tipos de pieza) se entrena en el repositorio
[trozado-pollos](https://github.com/Luis23345432/trozado-pollos); aquí se usa su versión v1.

![Pantalla En vivo](docs/img/en_vivo.png)

## Qué hace

| Pantalla | Para qué sirve |
|---|---|
| **En vivo** | Video de la faja con las piezas detectadas, la línea de conteo y el batch en proceso: total, conteo por pieza, avance y pollos equivalentes. Se actualiza solo, al instante. |
| **Histórico** | Piezas por día y por tipo de pieza, lista de batches, búsqueda por código de batch, filtro por estado del envío a SAP y exportación a Excel. |
| **Detalle de batch** | Conteo del batch, piezas cada pocos minutos, datos que se envían a SAP, historial de cambios y descarga de las piezas una por una. |
| **Configuración** | Solo administradores: cómo se abren y cierran los batches, formato de su código, materiales SAP de cada pieza, cámara y línea de conteo, umbral del modelo, usuarios y registro de actividad. |

Las cinco piezas son pierna, encuentro, media pechuga, ala y pierna entera.

## Cómo funciona

```mermaid
flowchart LR
    cam["Cámara IP<br/>o faja simulada"] --> vis["Servicio de visión<br/>YOLO + ByteTrack<br/>conteo por línea"]
    vis -- "video con detecciones" --> web["Web<br/>React"]
    vis -- "cada pieza contada" --> api["API<br/>FastAPI"]
    api <--> db[("PostgreSQL")]
    api -- "en vivo<br/>WebSocket" --> web
    api -- "batches cerrados" --> sap["SAP S/4HANA<br/>(por definir)"]
```

1. El **servicio de visión** lee la cámara, detecta las piezas, les da un número de seguimiento
   y cuenta cada una una sola vez, cuando su centro cruza la línea de conteo.
2. La **API** guarda cada pieza, la asigna al batch en proceso según las reglas que configuró el
   administrador y avisa a las pantallas abiertas.
3. Al cerrar un batch, la API prepara el **envío a SAP** y lo manda con reintentos.

Más detalle en [docs/arquitectura.md](docs/arquitectura.md).

## Probarlo

Necesitas [Docker Desktop](https://www.docker.com/products/docker-desktop/) abierto y
[GitHub CLI](https://cli.github.com/) con sesión iniciada (`gh auth login`), porque el
repositorio es privado. En Windows, corre los comandos en Git Bash o WSL.

```bash
gh repo clone Luis23345432/trozado-pollos-plataforma
cd trozado-pollos-plataforma
./scripts/preparar.sh                          # .env con claves, modelo y fotos de la faja simulada
docker compose --profile completo up -d --build
```

Abre **http://localhost:8080**. En vivo e Histórico se ven sin sesión. Para Configuración, entra
con el usuario `admin` y la contraseña que mostró `preparar.sh` (también está en `.env`, en
`ADMIN_CLAVE`).

- La primera vez tarda unos minutos, porque descarga PyTorch.
- Dentro de Docker en una Mac el modelo no usa la GPU y el video va a unos 7 cuadros por segundo.
  Para verlo fluido, corre los servicios sin Docker: [docs/desarrollo.md](docs/desarrollo.md).
- Para ver el histórico con datos:
  `docker compose exec api uv run --no-dev python -m app.cli datos-demo --dias 30`.
- Para apagar todo: `docker compose --profile completo down`. Los datos se conservan.

### Probar con la cámara del celular

En **Configuración → Cámara → Fuente de video**:

- **Android**, con la app *IP Webcam* y en el mismo Wi-Fi: `http://<ip-del-celular>:8080/video`.
- **iPhone con Mac** (Cámara de Continuidad, sin Docker): `1`. Si sale la cámara de la Mac, prueba `0`.

Guarda y reinicia el servicio de visión (`docker compose restart vision`). Para volver a la faja
simulada, escribe `faja_simulada`.

### Si algo falla

| Mensaje | Causa y solución |
|---|---|
| `address already in use` o `port is already allocated` | Otra copia de la plataforma ya está corriendo. Apágala antes de levantar esta. |
| `define POSTGRES_PASSWORD en .env` | Falta el `.env`: corre `./scripts/preparar.sh`. |
| El punto de la cámara está rojo | El servicio de visión no recibe video. Revisa con `docker compose logs vision`. |

## Documentación

| Documento | Contenido |
|---|---|
| [arquitectura.md](docs/arquitectura.md) | Componentes, base de datos y flujo de una pieza |
| [desarrollo.md](docs/desarrollo.md) | Correr todo en una laptop, datos de ejemplo y pruebas |
| [batches.md](docs/batches.md) | Modos de batch y formato del código |
| [sap.md](docs/sap.md) | Qué se envía a SAP y qué hay que pedir al equipo de SAP |
| [despliegue.md](docs/despliegue.md) | Instalación en la PC de planta con Docker |

## Estado

Fase 1: la plataforma completa funciona con una **faja simulada**, hecha con las fotos de prueba
del dataset pasando por la pantalla, porque todavía no hay video de la planta. Lo que falta:

- Cámara real y PC con GPU en planta, y validar el conteo contra un conteo manual.
- Modelo v2 entrenado con fotos de la planta (el v1 nunca vio la faja).
- El servicio de SAP para recibir los batches (hoy se escribe un JSON por batch).
- Tamaño y peso de las piezas: ya se guarda el tamaño de cada caja para usarlo después.
