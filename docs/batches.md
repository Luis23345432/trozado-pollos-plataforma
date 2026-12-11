# Batches

La producción no es continua, así que el conteo se separa por batch. Cada línea tiene su propia
configuración, que solo cambia un administrador en **Configuración → Batches**. Como todavía no
está definido cómo trabajará la planta, hay cinco modos para elegir.

## Modos

| Modo | Se abre | Se cierra | Barra de avance |
|---|---|---|---|
| **Manual** | El administrador, con el botón *Abrir batch* | El administrador | No |
| **Por duración** | El administrador, o solo con la siguiente pieza si se activa *Abrir el siguiente batch solo* | Al cumplir los minutos configurados | Por tiempo |
| **Por meta de piezas** | Igual que por duración | Al llegar a la cantidad de piezas | Por piezas |
| **Por turnos** | Con la primera pieza dentro de un turno | Al terminar el turno | Por tiempo |
| **Por pausa en la faja** | Con la primera pieza | Cuando pasan N minutos sin piezas; la hora de cierre es la de la última pieza | No |

En cualquier modo el administrador puede abrir o cerrar un batch a mano.

Reglas comunes:

- Una línea tiene como máximo un batch en proceso.
- Las piezas que pasan sin batch abierto **se cuentan igual**: aparecen en el total del día como
  "piezas sin batch".
- Un cambio de configuración vale desde el próximo batch. El batch en proceso conserva la
  duración o meta con la que se abrió.
- Los turnos pueden pasar la medianoche (22:00 a 06:00) y usan la hora de la planta.

## Código del batch

Todavía no se sabe qué número usará la planta (lote SAP, orden de producción u otro). Por eso el
código se puede:

- **Armar con un patrón** (automático), o
- **Escribir a mano** al abrir cada batch. Los batches que se abren solos usan el patrón.

El administrador puede cambiar el código de un batch mientras no se haya enviado a SAP.

Campos del patrón:

| Campo | Significado | Ejemplo (10 dic. 2026) |
|---|---|---|
| `{AAAA}` | año | 2026 |
| `{AA}` | año corto | 26 |
| `{MM}` | mes | 12 |
| `{DD}` | día | 10 |
| `{DDD}` | día del año | 344 |
| `{HH}`, `{mm}` | hora y minuto de apertura | 06, 30 |
| `{L}` | número de línea | 1 |
| `{T}` | número de turno | 2 |
| `{NN}`, `{NNN}` | correlativo del día en la línea (obligatorio) | 01, 001 |

Ejemplos:

| Patrón | Código |
|---|---|
| `{AAAA}{MM}{DD}-{NN}` | 20261210-01 |
| `{AA}{DDD}001{NN}` | 2634400101, con el mismo formato de 10 dígitos que el lote de SAP |
| `L{L}-{AAAA}{MM}{DD}-T{T}-{NN}` | L1-20261210-T2-01 |

Si un código ya existe, el correlativo sube hasta encontrar uno libre.
