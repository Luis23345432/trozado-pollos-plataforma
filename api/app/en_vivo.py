"""Estado en vivo de una línea: batch actual, conteos, ritmo y cámaras."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import batches
from .config import ajustes
from .modelos import (
    Batch,
    Camara,
    ClasePieza,
    ConfigBatch,
    ConteoBatchClase,
    ConteoDiario,
    ConteoEvento,
    Linea,
    Modelo,
)
from .piezas import clases_activas, piezas_por_pollo, pollos_equivalentes

LATIDO_MAX = timedelta(seconds=10)
VENTANA_RITMO = 30  # minutos


def clase_publica(c: ClasePieza) -> dict:
    return {"id": c.id, "codigo": c.codigo, "nombre": c.nombre, "color": c.color, "orden": c.orden}


def conteo_por_clase(db: Session, batch_id: int) -> dict[int, int]:
    return dict(
        db.execute(
            select(ConteoBatchClase.clase_id, ConteoBatchClase.cantidad).where(ConteoBatchClase.batch_id == batch_id)
        ).all()
    )


def resumen_batch(db: Session, batch: Batch, momento: datetime) -> dict:
    por_clase = conteo_por_clase(db, batch.id)
    return {
        "id": batch.id,
        "codigo": batch.codigo,
        "estado": batch.estado,
        "modo": batch.modo,
        "inicio": batch.inicio,
        "fin": batch.fin,
        "fin_planificado": batch.fin_planificado,
        "meta_piezas": batch.meta_piezas,
        "total": batch.total,
        "ultima_pieza": batch.ultima_pieza,
        "motivo_cierre": batch.motivo_cierre,
        "origen": batch.origen,
        "por_clase": {str(k): v for k, v in por_clase.items()},
        "pollos_equivalentes": round(pollos_equivalentes(db, por_clase), 1),
        "progreso": batches.progreso(batch, momento),
    }


def estado_camara(c: Camara, momento: datetime) -> dict:
    en_linea = c.ultimo_latido is not None and momento - c.ultimo_latido <= LATIDO_MAX
    return {
        "id": c.id,
        "nombre": c.nombre,
        "en_linea": en_linea,
        "ultimo_latido": c.ultimo_latido,
        "fps": c.estado.get("fps"),
        "fuente": c.estado.get("fuente"),
        "detector": c.estado.get("detector"),
        "resolucion": c.estado.get("resolucion"),
        "video_url": c.estado.get("video_url"),
    }


def instantanea(db: Session, linea_id: int, momento: datetime | None = None) -> dict:
    momento = momento or datetime.now(UTC)
    linea = db.get(Linea, linea_id)
    if linea is None:
        raise LookupError("La línea no existe.")
    cfg = db.get(ConfigBatch, linea_id)

    abierto = batches.batch_abierto(db, linea_id)
    ultimo = None
    if abierto is None:
        ultimo = db.scalar(
            select(Batch).where(Batch.linea_id == linea_id).order_by(Batch.inicio.desc()).limit(1)
        )

    hoy = momento.astimezone(ajustes().tz).date()
    filas_hoy = db.execute(
        select(ConteoDiario.clase_id, ConteoDiario.cantidad, ConteoDiario.sin_batch).where(
            ConteoDiario.fecha == hoy, ConteoDiario.linea_id == linea_id
        )
    ).all()
    hoy_por_clase = {clase_id: cantidad for clase_id, cantidad, _ in filas_hoy}

    desde = (momento - timedelta(minutes=VENTANA_RITMO)).replace(second=0, microsecond=0)
    minuto = func.date_trunc("minute", ConteoEvento.ts)
    serie = dict(
        db.execute(
            select(minuto, func.count())
            .where(ConteoEvento.linea_id == linea_id, ConteoEvento.ts >= desde)
            .group_by(minuto)
        ).all()
    )
    ritmo = []
    t = desde
    while t <= momento:
        ritmo.append({"t": t, "piezas": serie.get(t, 0)})
        t += timedelta(minutes=1)
    ultimos_5 = sum(p["piezas"] for p in ritmo[-6:-1])  # cinco minutos completos

    modelo = db.scalar(select(Modelo).where(Modelo.activo))
    return {
        "ahora": momento,
        "linea": {"id": linea.id, "nombre": linea.nombre},
        "config": {
            "modo": cfg.modo if cfg else "manual",
            "abre_con_pieza": batches.abre_con_pieza(cfg, momento) if cfg else False,
        },
        "clases": [clase_publica(c) for c in clases_activas(db)],
        "batch": resumen_batch(db, abierto, momento) if abierto else None,
        "ultimo_batch": resumen_batch(db, ultimo, momento) if ultimo else None,
        "hoy": {
            "fecha": hoy,
            "total": sum(hoy_por_clase.values()),
            "sin_batch": sum(s for _, _, s in filas_hoy),
            "por_clase": {str(k): v for k, v in hoy_por_clase.items()},
            "pollos_equivalentes": round(pollos_equivalentes(db, hoy_por_clase), 1),
        },
        "ritmo": {"piezas_min": round(ultimos_5 / 5, 1), "serie": ritmo},
        "piezas_por_pollo": piezas_por_pollo(db),
        "modelo": {"nombre": modelo.nombre, "version": modelo.version, "umbral": modelo.umbral} if modelo else None,
        "camaras": [estado_camara(c, momento) for c in linea.camaras if c.activa],
    }
