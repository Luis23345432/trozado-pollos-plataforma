"""Comunicación con la API: configuración, latidos y envío de piezas con reintentos."""

import logging
import threading
import time
import uuid
from collections import deque
from datetime import UTC, datetime

import httpx

from .conteo import Conteo

log = logging.getLogger(__name__)


class ClienteApi:
    def __init__(self, url: str, token: str, camara_id: int):
        self.camara_id = camara_id
        self.http = httpx.Client(base_url=url, headers={"Authorization": f"Bearer {token}"}, timeout=5.0)
        # Si la API no responde, las piezas esperan aquí y se reenvían; nada se pierde mientras el
        # servicio siga corriendo. Cada pieza lleva un uid, así un reenvío nunca se cuenta dos veces.
        self.pendientes: deque[dict] = deque(maxlen=500_000)
        self._lock = threading.Lock()
        threading.Thread(target=self._enviar_siempre, daemon=True).start()

    def config(self) -> dict:
        r = self.http.get(f"/api/vision/config/{self.camara_id}")
        r.raise_for_status()
        return r.json()

    def esperar_config(self) -> dict:
        while True:
            try:
                return self.config()
            except httpx.HTTPError as e:
                log.warning("La API no responde (%s). Reintento en 3 s.", e)
                time.sleep(3)

    def latido(self, datos: dict) -> None:
        try:
            self.http.post("/api/vision/latido", json={"camara_id": self.camara_id, **datos}).raise_for_status()
        except httpx.HTTPError as e:
            log.warning("No se pudo enviar el latido: %s", e)

    def encolar(self, conteo: Conteo, momento: datetime | None = None) -> None:
        with self._lock:
            self.pendientes.append({
                "uid": str(uuid.uuid4()),
                "ts": (momento or datetime.now(UTC)).isoformat(),
                "track_id": conteo.track_id % 2_000_000_000,
                "clase_indice": conteo.clase,
                "confianza": round(min(max(conteo.confianza, 0.0), 1.0), 4),
                "ancho_px": conteo.ancho_px,
                "alto_px": conteo.alto_px,
                "area_rel": round(conteo.area_rel, 6),
            })

    def _enviar_siempre(self) -> None:
        espera = 0.5
        while True:
            time.sleep(espera)
            with self._lock:
                lote = [self.pendientes[i] for i in range(min(len(self.pendientes), 1000))]
            if not lote:
                continue
            try:
                r = self.http.post("/api/vision/piezas", json={"camara_id": self.camara_id, "piezas": lote})
                r.raise_for_status()
                with self._lock:
                    for _ in lote:
                        self.pendientes.popleft()
                espera = 0.5
            except httpx.HTTPError as e:
                espera = min(espera * 2, 10)
                log.warning("No se pudieron enviar %s piezas (%s). Reintento en %.0f s.", len(lote), e, espera)
