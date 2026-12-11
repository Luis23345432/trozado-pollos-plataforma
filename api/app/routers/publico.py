"""Lectura en vivo: líneas, estado actual y WebSocket. No requiere sesión (pantallas de planta)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import sesion
from ..en_vivo import clase_publica, instantanea
from ..modelos import Linea
from ..piezas import clases_activas, piezas_por_pollo
from ..tiempo_real import central

router = APIRouter(prefix="/api", tags=["en vivo"])


@router.get("/lineas")
def lineas(db: Annotated[Session, Depends(sesion)]) -> list[dict]:
    filas = db.scalars(select(Linea).where(Linea.activa).order_by(Linea.id)).all()
    return [{"id": linea.id, "nombre": linea.nombre, "camaras": len(linea.camaras)} for linea in filas]


@router.get("/clases")
def clases(db: Annotated[Session, Depends(sesion)]) -> dict:
    return {"clases": [clase_publica(c) for c in clases_activas(db)], "piezas_por_pollo": piezas_por_pollo(db)}


@router.get("/en-vivo/{linea_id}")
def en_vivo(linea_id: int, db: Annotated[Session, Depends(sesion)]) -> dict:
    try:
        return instantanea(db, linea_id)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e


@router.websocket("/ws/en-vivo/{linea_id}")
async def ws_en_vivo(ws: WebSocket, linea_id: int) -> None:
    await central.conectar(ws, linea_id)
    try:
        while True:
            await ws.receive_text()  # el navegador no envía nada; esto detecta el cierre
    except WebSocketDisconnect:
        pass
    finally:
        central.desconectar(ws, linea_id)
