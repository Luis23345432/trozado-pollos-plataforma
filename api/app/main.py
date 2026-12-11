"""API de la plataforma de conteo de piezas."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from sqlalchemy import select

from . import batches, sap
from .config import ajustes
from .db import SesionLocal
from .modelos import Linea
from .particiones import asegurar_particiones_proximas
from .routers import admin, auth, historico, publico, vision
from .semilla import sembrar
from .tiempo_real import central

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("api")


def _evaluar_lineas() -> None:
    with SesionLocal() as db:
        ids = db.scalars(select(Linea.id).where(Linea.activa)).all()
    for linea_id in ids:
        with SesionLocal() as db:
            batches.evaluar(db, linea_id)
            db.commit()


def _cola_sap() -> None:
    with SesionLocal() as db:
        sap.procesar_cola(db)


def _particiones() -> None:
    with SesionLocal() as db:
        creadas = asegurar_particiones_proximas(db, datetime.now(ajustes().tz).date())
        if creadas:
            log.info("Particiones creadas: %s", ", ".join(creadas))


async def _cada(segundos: float, tarea: Callable[[], None]) -> None:
    while True:
        try:
            await asyncio.to_thread(tarea)
        except Exception:
            log.exception("Falló la tarea periódica %s", tarea.__name__)
        await asyncio.sleep(segundos)


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    with SesionLocal() as db:
        sembrar(db)
    _particiones()
    tareas: list[asyncio.Task] = []
    if ajustes().tareas_fondo:
        trabajos: list[Awaitable] = [
            _cada(2, _evaluar_lineas),
            _cada(10, _cola_sap),
            _cada(6 * 3600, _particiones),
            central.escuchar(),
            central.refrescar(),
        ]
        tareas = [asyncio.create_task(t) for t in trabajos]
    yield
    for t in tareas:
        t.cancel()


app = FastAPI(title="Conteo de piezas de pollo", version="0.1.0", lifespan=ciclo_de_vida)
for r in (auth.router, publico.router, historico.router, vision.router, admin.router):
    app.include_router(r)


@app.get("/api/salud")
def salud() -> dict:
    return {"ok": True}
