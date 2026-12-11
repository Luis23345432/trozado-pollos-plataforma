"""Envío del estado en vivo a los navegadores por WebSocket.

Cada vez que se registra una pieza o cambia un batch, la base de datos emite NOTIFY en el canal
`en_vivo` con el id de la línea. Cada proceso de la API escucha ese canal y manda el estado nuevo
a las pantallas conectadas a esa línea. Así funciona con varios procesos sin otro servicio.
"""

import asyncio
import logging
from collections import defaultdict

import psycopg
from fastapi import WebSocket
from fastapi.encoders import jsonable_encoder

from .config import ajustes
from .db import SesionLocal
from .en_vivo import instantanea

log = logging.getLogger(__name__)
ESPERA_AGRUPAR = 0.25  # segundos: junta varias piezas seguidas en un solo envío
REFRESCO = 5.0  # segundos: refresco periódico (reloj, barra de tiempo, estado de cámaras)


class Central:
    def __init__(self) -> None:
        self.conexiones: dict[int, set[WebSocket]] = defaultdict(set)
        self.pendientes: set[int] = set()

    async def conectar(self, ws: WebSocket, linea_id: int) -> None:
        await ws.accept()
        self.conexiones[linea_id].add(ws)
        await self.enviar(linea_id, solo=ws)

    def desconectar(self, ws: WebSocket, linea_id: int) -> None:
        self.conexiones[linea_id].discard(ws)

    def avisar(self, linea_id: int) -> None:
        if linea_id in self.pendientes or not self.conexiones.get(linea_id):
            return
        self.pendientes.add(linea_id)
        asyncio.get_running_loop().call_later(
            ESPERA_AGRUPAR, lambda: asyncio.ensure_future(self._enviar_pendiente(linea_id))
        )

    async def _enviar_pendiente(self, linea_id: int) -> None:
        self.pendientes.discard(linea_id)
        await self.enviar(linea_id)

    async def enviar(self, linea_id: int, solo: WebSocket | None = None) -> None:
        destinos = [solo] if solo else list(self.conexiones.get(linea_id, ()))
        if not destinos:
            return
        try:
            datos = await asyncio.to_thread(_calcular, linea_id)
        except LookupError:
            datos = {"error": "La línea no existe."}
        for ws in destinos:
            try:
                await ws.send_json(datos)
            except Exception:  # noqa: BLE001 - conexión cerrada
                self.desconectar(ws, linea_id)

    async def escuchar(self) -> None:
        url = ajustes().database_url.replace("postgresql+psycopg://", "postgresql://")
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(url, autocommit=True) as conn:
                    await conn.execute("LISTEN en_vivo")
                    async for aviso in conn.notifies():
                        try:
                            self.avisar(int(aviso.payload))
                        except ValueError:
                            continue
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("Se perdió la escucha de la base de datos (%s); reintento en 3 s.", e)
                await asyncio.sleep(3)

    async def refrescar(self) -> None:
        while True:
            await asyncio.sleep(REFRESCO)
            for linea_id, conexiones in list(self.conexiones.items()):
                if conexiones:
                    await self.enviar(linea_id)


def _calcular(linea_id: int) -> dict:
    with SesionLocal() as db:
        return jsonable_encoder(instantanea(db, linea_id))


central = Central()
