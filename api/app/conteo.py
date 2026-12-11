"""Registro de las piezas que cuenta el servicio de visión."""

import logging
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import batches
from .config import ajustes
from .db import notificar
from .modelos import Camara, ConteoBatchClase, ConteoDiario, ConteoEvento, Modelo
from .piezas import clases_activas

log = logging.getLogger(__name__)


@dataclass
class Pieza:
    uid: UUID
    ts: datetime
    track_id: int
    clase_indice: int
    confianza: float
    ancho_px: int | None = None
    alto_px: int | None = None
    area_rel: float | None = None


def registrar(db: Session, camara: Camara, piezas: list[Pieza]) -> dict:
    """Guarda las piezas, las asigna al batch que corresponde y actualiza los totales.

    Es idempotente: si el servicio de visión reenvía una pieza (mismo uid), no se cuenta dos veces.
    """
    cfg = batches.config_de_linea(db, camara.linea_id, bloquear=True)
    clases = {c.indice_modelo: c for c in clases_activas(db)}
    modelo_id = db.query(Modelo.id).filter(Modelo.activo).scalar()
    tz = ajustes().tz
    nuevas = repetidas = desconocidas = 0

    for pieza in sorted(piezas, key=lambda p: p.ts):
        clase = clases.get(pieza.clase_indice)
        if clase is None:
            desconocidas += 1
            continue
        batch = batches.batch_para_pieza(db, cfg, pieza.ts)
        insertada = db.execute(
            insert(ConteoEvento)
            .values(
                uid=pieza.uid,
                ts=pieza.ts,
                camara_id=camara.id,
                linea_id=camara.linea_id,
                batch_id=batch.id if batch else None,
                clase_id=clase.id,
                modelo_id=modelo_id,
                track_id=pieza.track_id,
                confianza=pieza.confianza,
                ancho_px=pieza.ancho_px,
                alto_px=pieza.alto_px,
                area_rel=pieza.area_rel,
            )
            .on_conflict_do_nothing(index_elements=["uid", "ts"])
            .returning(ConteoEvento.id)
        ).first()
        if insertada is None:
            repetidas += 1
            continue
        nuevas += 1

        if batch:
            db.execute(
                insert(ConteoBatchClase)
                .values(batch_id=batch.id, clase_id=clase.id, cantidad=1)
                .on_conflict_do_update(
                    index_elements=["batch_id", "clase_id"], set_={"cantidad": ConteoBatchClase.cantidad + 1}
                )
            )
            batch.total += 1
            batch.ultima_pieza = max(batch.ultima_pieza or pieza.ts, pieza.ts)

        sin_batch = 0 if batch else 1
        db.execute(
            insert(ConteoDiario)
            .values(
                fecha=pieza.ts.astimezone(tz).date(),
                linea_id=camara.linea_id,
                clase_id=clase.id,
                cantidad=1,
                sin_batch=sin_batch,
            )
            .on_conflict_do_update(
                index_elements=["fecha", "linea_id", "clase_id"],
                set_={"cantidad": ConteoDiario.cantidad + 1, "sin_batch": ConteoDiario.sin_batch + sin_batch},
            )
        )

        if batch and batch.meta_piezas and batch.total >= batch.meta_piezas:
            batches.cerrar(db, batch, pieza.ts, "meta")

    if desconocidas:
        log.warning("Se ignoraron %s piezas de clases que no están activas.", desconocidas)
    if nuevas:
        notificar(db, camara.linea_id)
    db.commit()
    return {"nuevas": nuevas, "repetidas": repetidas, "ignoradas": desconocidas}
