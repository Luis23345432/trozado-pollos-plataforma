# Arquitectura

## Componentes

| Carpeta | Qué es | Tecnología |
|---|---|---|
| `vision/` | Lee el video, detecta, sigue y cuenta las piezas. Sirve el video con las detecciones dibujadas. | Python 3.12, Ultralytics (YOLO26 + ByteTrack), OpenCV |
| `api/` | Reglas de batch, registro de piezas, histórico, usuarios y envío a SAP | FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 17 |
| `web/` | Pantallas En vivo, Histórico, Detalle de batch y Configuración | React 19, TypeScript, Vite, Tailwind CSS 4, shadcn/ui, TanStack Query, Recharts |

Todo corre en la red local de la planta, sin depender de internet.

## Recorrido de una pieza

```mermaid
sequenceDiagram
    participant C as Cámara
    participant V as Servicio de visión
    participant A as API
    participant D as PostgreSQL
    participant W as Pantallas
    C->>V: cuadro de video
    V->>V: detecta y sigue (ByteTrack)
    V->>V: ¿el centro cruzó la línea?
    V->>A: POST /api/vision/piezas (lote cada 0,5 s)
    A->>D: batch que corresponde (abre o cierra si toca)
    A->>D: guarda la pieza y suma los totales
    D-->>A: NOTIFY en_vivo
    A-->>W: estado nuevo por WebSocket
```

- **Una pieza, un conteo.** Cada pieza seguida se cuenta una vez, cuando su centro cruza la
  línea. Su tipo es el más votado durante todo el seguimiento, no el del último cuadro.
- **Sin pérdidas ni duplicados.** Si la API no responde, el servicio de visión guarda las piezas
  y las reenvía. Cada pieza lleva un identificador único, así un reenvío no se cuenta dos veces.
- **Varias líneas y cámaras.** Cada línea tiene sus cámaras, su configuración de batch y sus
  batches. Se corre un servicio de visión por cámara (`CAMARA_ID`).

## Base de datos

```mermaid
erDiagram
    linea ||--o{ camara : tiene
    linea ||--|| config_batch : "se configura con"
    linea ||--o{ batch : produce
    batch ||--o{ conteo_evento : agrupa
    batch ||--o{ conteo_batch_clase : "totales por pieza"
    batch ||--o| envio_sap : "se envía con"
    clase_pieza ||--o{ conteo_evento : clasifica
    modelo ||--o{ conteo_evento : "contó"
    camara ||--o{ conteo_evento : "vio"
    usuario ||--o{ auditoria : hizo
```

| Tabla | Contenido |
|---|---|
| `linea`, `camara` | Fajas y cámaras. La cámara guarda su fuente de video y la línea de conteo (dos puntos de 0 a 1). |
| `clase_pieza` | Las cinco piezas: índice en el modelo, color, **material SAP**, unidad y equivalencia para pollos. |
| `modelo` | Versión, huella SHA-256 de los pesos y umbral de confianza. |
| `config_batch` | Modo de batch de cada línea y patrón del código. |
| `batch` | Código, línea, inicio, fin, fin planificado o meta, total, cómo se abrió y cerró, quién. |
| `conteo_evento` | **Una fila por pieza**: hora, batch, pieza, seguimiento, confianza y tamaño de la caja. Particionada por mes. |
| `conteo_batch_clase`, `conteo_diario` | Totales por batch y por día ya sumados, para que las pantallas respondan rápido. |
| `envio_sap` | Cola de envíos a SAP con estado, intentos, error y respuesta. |
| `usuario`, `auditoria` | Usuarios con rol (operador, supervisor, admin) y registro de cada cambio. |

Las horas se guardan en UTC. Los totales por día usan la fecha de la planta (`ZONA_HORARIA`,
America/Lima por defecto).

`conteo_evento` crece rápido: una faja puede contar decenas de miles de piezas al día. Por eso
cada mes es una partición separada (la API las crea por adelantado) y las pantallas leen los
totales ya sumados en lugar de contar filas.

## Tiempo real

Cuando se registra una pieza o cambia un batch, PostgreSQL emite `NOTIFY en_vivo` con el número
de línea. Cada proceso de la API lo escucha y manda el estado nuevo a las pantallas conectadas a
esa línea por WebSocket (`/api/ws/en-vivo/{linea}`), agrupando las piezas de un cuarto de
segundo. Además refresca cada 5 s el reloj, la barra de tiempo y el estado de la cámara.

## Video

El servicio de visión dibuja las cajas, el número de seguimiento y la línea de conteo sobre cada
cuadro, y lo sirve como MJPEG en `/video.mjpg` (puerto 8001). La web lo muestra en `/video/`, que
el servidor de desarrollo o nginx redirigen al servicio. Como las cajas van dentro del mismo
cuadro, nunca quedan desfasadas del video. Para varias pantallas a la vez o por internet se
puede cambiar a WebRTC (por ejemplo con MediaMTX) sin tocar el resto.

## Seguridad

- En vivo e Histórico se pueden ver sin sesión (pantallas de planta en la red local).
  Configuración y las acciones sobre batches requieren el rol admin.
- La sesión es una cookie `httpOnly` firmada. Las contraseñas se guardan con Argon2.
- El servicio de visión se autentica con `VISION_TOKEN`.
