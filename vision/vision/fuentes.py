"""Fuentes de video: cámara RTSP, archivo de video, webcam o la faja simulada."""

import random
import threading
import time
from collections import OrderedDict
from pathlib import Path

import cv2
import numpy as np

from .conteo import Deteccion

EXTENSIONES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


class FuenteVideo:
    """Lee una cámara (RTSP o webcam) o un archivo. Los archivos se repiten al terminar."""

    def __init__(self, origen: str):
        self.origen = origen
        self.en_vivo = origen.isdigit() or "://" in origen
        self.cap = cv2.VideoCapture(int(origen) if origen.isdigit() else origen)
        if not self.cap.isOpened():
            raise RuntimeError(f"No se pudo abrir la fuente de video: {origen}")
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
        self.nombre = "cámara" if self.en_vivo else f"video {Path(origen).name}"
        self._ultimo = None
        self._lock = threading.Lock()
        if self.en_vivo:
            # Un hilo lee sin parar y se queda con el último cuadro: así no se acumula retraso.
            threading.Thread(target=self._leer_siempre, daemon=True).start()

    def _leer_siempre(self) -> None:
        while True:
            ok, cuadro = self.cap.read()
            if not ok:
                time.sleep(0.5)
                self.cap.release()
                self.cap = cv2.VideoCapture(int(self.origen) if self.origen.isdigit() else self.origen)
                continue
            with self._lock:
                self._ultimo = cuadro

    def leer(self) -> tuple[np.ndarray | None, list[Deteccion] | None]:
        if self.en_vivo:
            for _ in range(100):
                with self._lock:
                    cuadro, self._ultimo = self._ultimo, None
                if cuadro is not None:
                    return cuadro, None
                time.sleep(0.01)
            return None, None
        ok, cuadro = self.cap.read()
        if not ok:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, cuadro = self.cap.read()
        return (cuadro if ok else None), None


class FajaSimulada:
    """Video simulado: fotos de un dataset YOLO pasando de izquierda a derecha, como en una faja.

    Devuelve también las cajas reales de las etiquetas (sirven para el detector "etiquetas",
    que no necesita el modelo).
    """

    ALTO_FOTO = 640
    ESPACIO = 28

    def __init__(self, carpeta: Path, velocidad: float = 170.0, fps: float = 25.0,
                 tamano: tuple[int, int] = (1280, 720), semilla: int = 11):
        carpeta = Path(carpeta)
        if not carpeta.is_dir():
            raise RuntimeError(f"No existe la carpeta de imágenes de la faja simulada: {carpeta}")
        self.fotos = sorted(p for p in carpeta.iterdir() if p.suffix.lower() in EXTENSIONES)
        if not self.fotos:
            raise RuntimeError(f"La carpeta {carpeta} no tiene imágenes.")
        random.Random(semilla).shuffle(self.fotos)
        self.etiquetas_dir = carpeta.parent.parent / "labels" / carpeta.name
        self.ancho, self.alto = tamano
        self.fps = fps
        self.paso = velocidad / fps
        self.nombre = "faja simulada"
        self._cache: OrderedDict[int, tuple[np.ndarray, list]] = OrderedDict()
        # Posición de cada foto en la faja (todas se escalan a ALTO_FOTO de alto).
        self.anchos, self.x = [], []
        x = 0
        for p in self.fotos:
            h, w = self._tamano(p)
            ancho = round(w * self.ALTO_FOTO / h)
            self.anchos.append(ancho)
            self.x.append(x)
            x += ancho + self.ESPACIO
        self.largo = x
        self.avance = 0.0
        self.vuelta = 0

    @staticmethod
    def _tamano(ruta: Path) -> tuple[int, int]:
        im = cv2.imread(str(ruta), cv2.IMREAD_REDUCED_GRAYSCALE_8)
        if im is None:
            raise RuntimeError(f"No se pudo leer {ruta}")
        return im.shape[0] * 8, im.shape[1] * 8

    def _foto(self, i: int) -> tuple[np.ndarray, list]:
        if i in self._cache:
            self._cache.move_to_end(i)
            return self._cache[i]
        im = cv2.imread(str(self.fotos[i]))
        im = cv2.resize(im, (self.anchos[i], self.ALTO_FOTO), interpolation=cv2.INTER_AREA)
        cajas = []
        etiqueta = self.etiquetas_dir / f"{self.fotos[i].stem}.txt"
        if etiqueta.exists():
            for j, linea in enumerate(etiqueta.read_text().split("\n")):
                partes = linea.split()
                if len(partes) == 5:
                    c, cx, cy, w, h = int(partes[0]), *map(float, partes[1:])
                    cajas.append((j, c, cx, cy, w, h))
        self._cache[i] = (im, cajas)
        if len(self._cache) > 12:
            self._cache.popitem(last=False)
        return im, cajas

    def leer(self) -> tuple[np.ndarray, list[Deteccion]]:
        cuadro = np.empty((self.alto, self.ancho, 3), np.uint8)
        cuadro[:] = (52, 50, 46)  # banda de la faja
        # Listones de la faja, que avanzan con ella.
        desplazamiento = int(self.avance) % 64
        for x in range(desplazamiento - 64, self.ancho, 64):
            cv2.line(cuadro, (x, 0), (x, self.alto), (60, 58, 54), 2)
        y0 = (self.alto - self.ALTO_FOTO) // 2
        verdad = []
        for i, (x_i, w_i) in enumerate(zip(self.x, self.anchos, strict=True)):
            izquierda = int(self.avance - x_i - w_i)  # la primera foto entra por la izquierda
            if izquierda >= self.ancho or izquierda + w_i <= 0:
                continue
            im, cajas = self._foto(i)
            a, b = max(izquierda, 0), min(izquierda + w_i, self.ancho)
            cuadro[y0:y0 + self.ALTO_FOTO, a:b] = im[:, a - izquierda:b - izquierda]
            for j, c, cx, cy, w, h in cajas:
                x1 = izquierda + (cx - w / 2) * w_i
                x2 = izquierda + (cx + w / 2) * w_i
                if x2 <= 0 or x1 >= self.ancho:
                    continue
                verdad.append(Deteccion(
                    track_id=self.vuelta * 1_000_000 + i * 100 + j, clase=c, confianza=1.0,
                    x1=max(x1, 0), y1=y0 + (cy - h / 2) * self.ALTO_FOTO,
                    x2=min(x2, self.ancho), y2=y0 + (cy + h / 2) * self.ALTO_FOTO,
                ))
        self.avance += self.paso
        if self.avance - self.largo > self.ancho:
            self.avance, self.vuelta = 0.0, self.vuelta + 1
        return cuadro, verdad
