"""Envío de los batches cerrados a SAP.

Al cerrar un batch se guarda un registro en `envio_sap` con el contenido a enviar (patrón
outbox). Un proceso de fondo lo envía con reintentos, así un corte de red o de SAP no pierde
datos. El adaptador real hacia SAP S/4HANA se define con el equipo de SAP; mientras tanto el
adaptador "archivo" escribe un JSON por batch con el mismo contenido (ver docs/sap.md).
"""

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import ajustes
from .modelos import Batch, ClasePieza, ConteoBatchClase, EnvioSap, Modelo
from .piezas import piezas_por_pollo, pollos_equivalentes

log = logging.getLogger(__name__)
VERSION_PAYLOAD = 1


def construir_payload(db: Session, batch: Batch) -> dict:
    filas = db.execute(
        select(ClasePieza, ConteoBatchClase.cantidad)
        .join(ConteoBatchClase, ConteoBatchClase.clase_id == ClasePieza.id)
        .where(ConteoBatchClase.batch_id == batch.id, ConteoBatchClase.cantidad > 0)
        .order_by(ClasePieza.orden)
    ).all()
    posiciones = [
        {
            "pieza": clase.codigo,
            "material": clase.material_sap,
            "cantidad": cantidad,
            "unidad": clase.unidad_sap,
        }
        for clase, cantidad in filas
    ]
    faltan = [p["pieza"] for p in posiciones if not p["material"]]
    modelo = db.get(Modelo, batch.modelo_id) if batch.modelo_id else None
    por_clase = {clase.id: cantidad for clase, cantidad in filas}
    return {
        "version": VERSION_PAYLOAD,
        "batch": batch.codigo,
        "linea": batch.linea.nombre,
        "inicio": batch.inicio.isoformat(),
        "fin": batch.fin.isoformat() if batch.fin else None,
        "total_piezas": batch.total,
        "pollos_equivalentes": round(pollos_equivalentes(db, por_clase), 1),
        "piezas_por_pollo": piezas_por_pollo(db),
        "posiciones": posiciones,
        "modelo": f"{modelo.nombre} {modelo.version}" if modelo else None,
        "origen": batch.origen,
        "advertencias": [f"La pieza {p} no tiene material SAP configurado." for p in faltan],
        "generado": datetime.now(UTC).isoformat(),
    }


def encolar(db: Session, batch: Batch) -> EnvioSap | None:
    if ajustes().sap_adaptador == "deshabilitado":
        return None
    payload = construir_payload(db, batch)
    envio = db.scalar(select(EnvioSap).where(EnvioSap.batch_id == batch.id))
    if envio is None:
        envio = EnvioSap(batch_id=batch.id, adaptador=ajustes().sap_adaptador, payload=payload)
        db.add(envio)
    else:
        envio.payload = payload
        envio.estado = "pendiente"
        envio.adaptador = ajustes().sap_adaptador
    envio.proximo_intento = datetime.now(UTC)
    envio.ultimo_error = None
    db.flush()
    return envio


class Adaptador(Protocol):
    def enviar(self, payload: dict) -> dict: ...


class AdaptadorArchivo:
    """Escribe un JSON por batch. Sirve para probar el flujo y como respaldo de exportación."""

    def enviar(self, payload: dict) -> dict:
        carpeta = ajustes().sap_salida_dir
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre = "".join(c if c.isalnum() or c in "-_" else "_" for c in payload["batch"])
        destino = carpeta / f"{nombre}.json"
        temporal = destino.with_suffix(".tmp")
        temporal.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporal.replace(destino)
        return {"archivo": str(destino)}


def adaptador(nombre: str) -> Adaptador:
    if nombre == "archivo":
        return AdaptadorArchivo()
    raise RuntimeError(f"Adaptador SAP desconocido: {nombre}")


def espera_reintento(intentos: int) -> timedelta:
    return timedelta(minutes=min(2 ** (intentos - 1), 60))


def procesar_cola(db: Session, limite: int = 20) -> int:
    """Envía los registros pendientes o con error cuyo próximo intento ya llegó."""
    momento = datetime.now(UTC)
    envios = db.scalars(
        select(EnvioSap)
        .where(EnvioSap.estado.in_(("pendiente", "error")), EnvioSap.proximo_intento <= momento)
        .order_by(EnvioSap.id)
        .limit(limite)
        .with_for_update(skip_locked=True)
    ).all()
    for envio in envios:
        envio.intentos += 1
        try:
            envio.respuesta = adaptador(envio.adaptador).enviar(envio.payload)
            envio.estado = "enviado"
            envio.enviado = momento
            envio.ultimo_error = None
        except Exception as e:  # noqa: BLE001 - cualquier fallo se reintenta
            log.warning("Fallo el envío a SAP del batch %s: %s", envio.batch_id, e)
            envio.estado = "error"
            envio.ultimo_error = str(e)[:1000]
            envio.proximo_intento = momento + espera_reintento(envio.intentos)
    db.commit()
    return len(envios)
