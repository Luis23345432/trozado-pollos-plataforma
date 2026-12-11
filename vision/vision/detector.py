"""Detectores: YOLO con seguimiento ByteTrack, o las etiquetas del dataset (sin modelo)."""

from pathlib import Path

import numpy as np

from .conteo import Deteccion


class DetectorYolo:
    nombre = "yolo"

    def __init__(self, ruta: Path, umbral: float, imgsz: int, dispositivo: str | None = None):
        from ultralytics import YOLO  # importación diferida: solo si se usa el modelo

        if not Path(ruta).exists():
            raise RuntimeError(f"No se encontró el modelo en {ruta}. Descárgalo del Release v1 (ver docs/desarrollo.md).")
        self.modelo = YOLO(str(ruta), task="detect")
        self.umbral, self.imgsz, self.dispositivo = umbral, imgsz, dispositivo

    def detectar(self, cuadro: np.ndarray, verdad: list[Deteccion] | None = None) -> list[Deteccion]:
        r = self.modelo.track(
            cuadro, persist=True, conf=self.umbral, imgsz=self.imgsz, tracker="bytetrack.yaml",
            device=self.dispositivo, verbose=False,
        )[0]
        if r.boxes is None or r.boxes.id is None:
            return []
        return [
            Deteccion(int(t), int(c), float(p), *map(float, xyxy))
            for t, c, p, xyxy in zip(
                r.boxes.id.int().tolist(), r.boxes.cls.int().tolist(), r.boxes.conf.tolist(),
                r.boxes.xyxy.tolist(), strict=True,
            )
        ]


class DetectorEtiquetas:
    """Usa las cajas reales de la faja simulada. Sirve para probar la plataforma sin el modelo."""

    nombre = "etiquetas"

    def __init__(self):
        self.umbral, self.imgsz = 0.0, 0

    def detectar(self, cuadro: np.ndarray, verdad: list[Deteccion] | None = None) -> list[Deteccion]:
        return list(verdad or [])
