"""Histórico: piezas por día, lista de batches, detalle y exportación a CSV."""

import csv
import io
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from ..config import ajustes
from ..db import sesion
from ..en_vivo import clase_publica, conteo_por_clase, resumen_batch
from ..modelos import Auditoria, Batch, ClasePieza, ConteoBatchClase, ConteoDiario, ConteoEvento, EnvioSap
from ..piezas import clases_activas, pollos_equivalentes

router = APIRouter(prefix="/api", tags=["histórico"])
Db = Annotated[Session, Depends(sesion)]
EstadoSap = Literal["en_proceso", "pendiente", "enviado", "error", "sin_envio"]
MAX_DIAS = 400


def _rango_utc(desde: date, hasta: date) -> tuple[datetime, datetime]:
    tz = ajustes().tz
    return (
        datetime.combine(desde, time(0), tz).astimezone(UTC),
        datetime.combine(hasta + timedelta(days=1), time(0), tz).astimezone(UTC),
    )


def _validar_rango(desde: date, hasta: date) -> None:
    if hasta < desde:
        raise HTTPException(422, "La fecha final es anterior a la inicial.")
    if (hasta - desde).days > MAX_DIAS:
        raise HTTPException(422, f"El rango puede tener como máximo {MAX_DIAS} días.")


@router.get("/historico/resumen")
def resumen(db: Db, desde: date, hasta: date, linea_id: int | None = None) -> dict:
    _validar_rango(desde, hasta)
    consulta = select(
        ConteoDiario.fecha, ConteoDiario.clase_id, func.sum(ConteoDiario.cantidad), func.sum(ConteoDiario.sin_batch)
    ).where(ConteoDiario.fecha.between(desde, hasta))
    if linea_id:
        consulta = consulta.where(ConteoDiario.linea_id == linea_id)
    filas = db.execute(consulta.group_by(ConteoDiario.fecha, ConteoDiario.clase_id)).all()

    dias: dict[date, dict] = {}
    totales: dict[int, int] = {}
    sin_batch = 0
    for fecha, clase_id, cantidad, sin in filas:
        dia = dias.setdefault(fecha, {"fecha": fecha, "total": 0, "por_clase": {}})
        dia["por_clase"][str(clase_id)] = int(cantidad)
        dia["total"] += int(cantidad)
        totales[clase_id] = totales.get(clase_id, 0) + int(cantidad)
        sin_batch += int(sin)

    t0, t1 = _rango_utc(desde, hasta)
    n_batches = select(func.count()).select_from(Batch).where(Batch.inicio >= t0, Batch.inicio < t1)
    if linea_id:
        n_batches = n_batches.where(Batch.linea_id == linea_id)

    # Todos los días del rango, también los que no tuvieron producción.
    serie = []
    d = desde
    while d <= hasta:
        serie.append(dias.get(d, {"fecha": d, "total": 0, "por_clase": {}}))
        d += timedelta(days=1)
    return {
        "desde": desde,
        "hasta": hasta,
        "clases": [clase_publica(c) for c in clases_activas(db)],
        "total": sum(totales.values()),
        "sin_batch": sin_batch,
        "por_clase": {str(k): v for k, v in totales.items()},
        "pollos_equivalentes": round(pollos_equivalentes(db, totales), 1),
        "batches": db.scalar(n_batches) or 0,
        "dias_con_produccion": len(dias),
        "dias": serie,
    }


def _consulta_batches(
    desde: date | None, hasta: date | None, linea_id: int | None, q: str | None, estado_sap: EstadoSap | None
) -> Select:
    consulta = select(Batch, EnvioSap.estado, EnvioSap.adaptador).outerjoin(EnvioSap, EnvioSap.batch_id == Batch.id)
    if desde and hasta:
        _validar_rango(desde, hasta)
        t0, t1 = _rango_utc(desde, hasta)
        consulta = consulta.where(Batch.inicio >= t0, Batch.inicio < t1)
    if linea_id:
        consulta = consulta.where(Batch.linea_id == linea_id)
    if q:
        consulta = consulta.where(Batch.codigo.ilike(f"%{q.strip()}%"))
    if estado_sap == "en_proceso":
        consulta = consulta.where(Batch.estado == "en_proceso")
    elif estado_sap == "sin_envio":
        consulta = consulta.where(Batch.estado == "cerrado", EnvioSap.id.is_(None))
    elif estado_sap:
        consulta = consulta.where(EnvioSap.estado == estado_sap)
    return consulta


def _fila_batch(batch: Batch, estado_envio: str | None, adaptador: str | None, por_clase: dict[int, int]) -> dict:
    return {
        "id": batch.id,
        "codigo": batch.codigo,
        "linea": batch.linea.nombre,
        "linea_id": batch.linea_id,
        "estado": batch.estado,
        "modo": batch.modo,
        "inicio": batch.inicio,
        "fin": batch.fin,
        "total": batch.total,
        "por_clase": {str(k): v for k, v in por_clase.items()},
        "motivo_cierre": batch.motivo_cierre,
        "origen": batch.origen,
        "estado_sap": "en_proceso" if batch.estado == "en_proceso" else (estado_envio or "sin_envio"),
        "adaptador_sap": adaptador,
    }


def _por_clase_de(db: Session, ids: list[int]) -> dict[int, dict[int, int]]:
    resultado: dict[int, dict[int, int]] = {i: {} for i in ids}
    if ids:
        filas = db.execute(
            select(ConteoBatchClase.batch_id, ConteoBatchClase.clase_id, ConteoBatchClase.cantidad).where(
                ConteoBatchClase.batch_id.in_(ids)
            )
        ).all()
        for batch_id, clase_id, cantidad in filas:
            resultado[batch_id][clase_id] = cantidad
    return resultado


@router.get("/batches")
def lista_batches(
    db: Db,
    desde: date | None = None,
    hasta: date | None = None,
    linea_id: int | None = None,
    q: str | None = None,
    estado_sap: EstadoSap | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict:
    consulta = _consulta_batches(desde, hasta, linea_id, q, estado_sap)
    total_filas = db.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    filas = db.execute(
        consulta.order_by(Batch.inicio.desc()).offset((pagina - 1) * por_pagina).limit(por_pagina)
    ).all()
    por_clase = _por_clase_de(db, [b.id for b, _, _ in filas])
    return {
        "total_filas": total_filas,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "filas": [_fila_batch(b, estado, adaptador, por_clase[b.id]) for b, estado, adaptador in filas],
    }


def _csv(nombre: str, encabezado: list[str], filas) -> StreamingResponse:
    # Separador ";" y BOM para que Excel en español lo abra con columnas y tildes correctas.
    buffer = io.StringIO()
    buffer.write("﻿")
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(encabezado)
    escritor.writerows(filas)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


def _hora_local(momento: datetime | None) -> str:
    return momento.astimezone(ajustes().tz).strftime("%Y-%m-%d %H:%M:%S") if momento else ""


@router.get("/batches.csv")
def exportar_batches(
    db: Db,
    desde: date | None = None,
    hasta: date | None = None,
    linea_id: int | None = None,
    q: str | None = None,
    estado_sap: EstadoSap | None = None,
) -> StreamingResponse:
    filas = db.execute(_consulta_batches(desde, hasta, linea_id, q, estado_sap).order_by(Batch.inicio)).all()
    clases = clases_activas(db)
    por_clase = _por_clase_de(db, [b.id for b, _, _ in filas])
    datos = [
        [
            b.codigo,
            b.linea.nombre,
            _hora_local(b.inicio),
            _hora_local(b.fin),
            b.estado,
            b.total,
            *[por_clase[b.id].get(c.id, 0) for c in clases],
            "en_proceso" if b.estado == "en_proceso" else (estado or "sin_envio"),
            b.origen,
        ]
        for b, estado, _ in filas
    ]
    encabezado = ["batch", "linea", "inicio", "fin", "estado", "total", *[c.nombre for c in clases], "estado_sap", "origen"]
    return _csv(f"batches_{desde or 'todo'}_{hasta or ''}.csv".replace("_.csv", ".csv"), encabezado, datos)


def _intervalo_serie(batch: Batch) -> int:
    """Minutos por barra en la gráfica del batch, según su duración."""
    duracion = ((batch.fin or datetime.now(UTC)) - batch.inicio).total_seconds() / 3600
    return 1 if duracion <= 3 else 5 if duracion <= 12 else 15


@router.get("/batches/{batch_id}")
def detalle_batch(batch_id: int, db: Db) -> dict:
    batch = db.get(Batch, batch_id)
    if batch is None:
        raise HTTPException(404, "El batch no existe.")
    momento = datetime.now(UTC)
    minutos = _intervalo_serie(batch)
    tramo = func.date_bin(timedelta(minutes=minutos), ConteoEvento.ts, batch.inicio)
    filas = db.execute(
        select(tramo, ConteoEvento.clase_id, func.count())
        .where(ConteoEvento.batch_id == batch.id, ConteoEvento.ts >= batch.inicio - timedelta(minutes=1))
        .group_by(tramo, ConteoEvento.clase_id)
        .order_by(tramo)
    ).all()
    serie: dict[datetime, dict] = {}
    for t, clase_id, n in filas:
        serie.setdefault(t, {"t": t, "por_clase": {}})["por_clase"][str(clase_id)] = n

    envio = batch.envio
    historial = db.execute(
        select(Auditoria)
        .where(Auditoria.entidad == "batch", Auditoria.entidad_id == str(batch.id))
        .order_by(Auditoria.ts)
    ).scalars()
    por_clase = conteo_por_clase(db, batch.id)
    return {
        **resumen_batch(db, batch, momento),
        "linea": {"id": batch.linea_id, "nombre": batch.linea.nombre},
        "motivo_apertura": batch.motivo_apertura,
        "abierto_por": batch.abierto_por.nombre if batch.abierto_por else None,
        "cerrado_por": batch.cerrado_por.nombre if batch.cerrado_por else None,
        "notas": batch.notas,
        "clases": [clase_publica(c) for c in clases_activas(db)],
        "materiales": {
            str(c.id): c.material_sap for c in db.scalars(select(ClasePieza).where(ClasePieza.id.in_(list(por_clase))))
        },
        "minutos_por_tramo": minutos,
        "serie": list(serie.values()),
        "envio_sap": {
            "estado": envio.estado,
            "adaptador": envio.adaptador,
            "intentos": envio.intentos,
            "ultimo_error": envio.ultimo_error,
            "proximo_intento": envio.proximo_intento,
            "enviado": envio.enviado,
            "payload": envio.payload,
            "respuesta": envio.respuesta,
        }
        if envio
        else None,
        "historial": [
            {"ts": a.ts, "accion": a.accion, "usuario": a.usuario.nombre if a.usuario else None, "detalle": a.detalle}
            for a in historial
        ],
    }


@router.get("/batches/{batch_id}/piezas.csv")
def exportar_piezas(batch_id: int, db: Db) -> StreamingResponse:
    batch = db.get(Batch, batch_id)
    if batch is None:
        raise HTTPException(404, "El batch no existe.")
    nombres = dict(db.execute(select(ClasePieza.id, ClasePieza.nombre)).all())
    filas = db.execute(
        select(ConteoEvento).where(ConteoEvento.batch_id == batch.id).order_by(ConteoEvento.ts)
    ).scalars()
    datos = (
        [_hora_local(e.ts), nombres.get(e.clase_id, e.clase_id), e.track_id, f"{e.confianza:.3f}", e.ancho_px, e.alto_px]
        for e in filas
    )
    return _csv(
        f"batch_{batch.codigo}_piezas.csv",
        ["hora", "pieza", "seguimiento", "confianza", "ancho_px", "alto_px"],
        datos,
    )


@router.get("/buscar")
def buscar(db: Db, q: Annotated[str, Query(min_length=1)]) -> list[dict]:
    filas = db.scalars(
        select(Batch)
        .where(or_(Batch.codigo.ilike(f"%{q.strip()}%")))
        .order_by(Batch.inicio.desc())
        .limit(8)
    ).all()
    return [{"id": b.id, "codigo": b.codigo, "inicio": b.inicio, "estado": b.estado, "total": b.total} for b in filas]
