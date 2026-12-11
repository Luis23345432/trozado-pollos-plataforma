# Envío a SAP

## Cómo funciona

Al cerrarse un batch, la API arma el contenido del envío y lo guarda en la tabla `envio_sap`
(patrón *outbox*). Un proceso de fondo lo envía cada 10 s. Si falla, reintenta con espera
creciente (1, 2, 4… hasta 60 min) y guarda el error. Así, un corte de red o de SAP no pierde
datos y nada se envía dos veces por error.

Estados: **por enviar**, **enviado** y **error**. Con el adaptador `archivo`, un batch enviado aparece como "Exportado a JSON", porque todavía no llega a SAP. En el detalle de cada batch se ve el estado,
los intentos, el último error y el contenido exacto. El administrador puede reenviar un batch.

## Adaptadores

`SAP_ADAPTADOR` en `.env` elige cómo se envía:

| Valor | Qué hace |
|---|---|
| `archivo` | Escribe un JSON por batch en `SAP_SALIDA_DIR`. Es el modo actual: sirve para probar el flujo y como respaldo. |
| `deshabilitado` | No prepara envíos. |

El adaptador hacia SAP S/4HANA se agrega en `api/app/sap.py` cuando el equipo de SAP defina el
servicio. Solo tiene que implementar `enviar(payload) -> respuesta`; la cola, los reintentos y
las pantallas ya funcionan.

## Contenido

```json
{
  "version": 1,
  "batch": "2634400101",
  "linea": "Línea 1",
  "inicio": "2026-12-10T11:00:00+00:00",
  "fin": "2026-12-10T12:00:00+00:00",
  "total_piezas": 3150,
  "pollos_equivalentes": 432.5,
  "piezas_por_pollo": 8,
  "posiciones": [
    { "pieza": "pierna", "material": "<código SAP>", "cantidad": 702, "unidad": "UN" },
    { "pieza": "encuentro", "material": "<código SAP>", "cantidad": 690, "unidad": "UN" },
    { "pieza": "media_pechuga", "material": "<código SAP>", "cantidad": 698, "unidad": "UN" },
    { "pieza": "ala", "material": "<código SAP>", "cantidad": 745, "unidad": "UN" },
    { "pieza": "pierna_entera", "material": "<código SAP>", "cantidad": 315, "unidad": "UN" }
  ],
  "modelo": "YOLO26s trozado v1",
  "origen": "planta",
  "advertencias": [],
  "generado": "2026-12-10T12:00:03+00:00"
}
```

Las horas van en UTC (ISO 8601). Si una pieza no tiene material SAP configurado, se envía igual
con `material: null` y una advertencia. Los materiales se configuran en
**Configuración → Piezas y SAP**.

## Qué definir con el equipo de SAP

1. **Qué es el batch en SAP**: el lote (`CHARG`), la orden de producción (`AUFNR`) u otro número.
   Define el patrón del código o si se escribe a mano.
2. **Qué documento se crea**: una notificación de la orden de producción, un movimiento de
   mercancías (por ejemplo, una entrada 101 por pieza) o solo un registro en una tabla Z.
3. **Cómo se recibe**: un servicio OData de S/4HANA, un RFC o una tabla Z con su servicio web.
   Hace falta la URL, el método de autenticación y un usuario técnico para QAS y para PRD.
4. **Materiales**: el código de material de cada pieza y la unidad (unidades o kilos).
5. **Centro y almacén** de la planta, si el documento los pide.
6. **Respuesta**: qué devuelve SAP (número de documento) para guardarlo en `respuesta`.
7. **Correcciones**: qué hacer si un batch se corrige después de enviado (anular y reenviar).
