"""Servicio de visión: lee el video, detecta y sigue las piezas, las cuenta y las envía a la API.

    uv run python -m vision
"""

import logging
import time

import cv2

from .cliente_api import ClienteApi
from .config import Ajustes
from .conteo import ContadorLinea
from .detector import DetectorEtiquetas, DetectorYolo
from .dibujo import dibujar
from .fuentes import FajaSimulada, FuenteVideo
from .servidor_video import Emisor, servir

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("vision")
REFRESCO_CONFIG = 15.0
LATIDO = 2.0


def crear_fuente(aj: Ajustes, origen: str):
    if origen == "faja_simulada":
        if aj.faja_dir is None:
            raise SystemExit("Para la faja simulada define FAJA_DIR (carpeta images/test de un dataset YOLO).")
        return FajaSimulada(aj.faja_dir, velocidad=aj.velocidad_faja)
    return FuenteVideo(origen)


def crear_detector(aj: Ajustes, cfg: dict, fuente):
    modelo = cfg["modelo"] or {"umbral": 0.15, "imgsz": 640}
    eleccion = aj.detector
    if eleccion == "auto":
        eleccion = "yolo" if aj.modelo_path.exists() or not isinstance(fuente, FajaSimulada) else "etiquetas"
    if eleccion == "etiquetas":
        if not isinstance(fuente, FajaSimulada):
            raise SystemExit("El detector 'etiquetas' solo funciona con la faja simulada.")
        log.info("Detector: etiquetas del dataset (sin modelo).")
        return DetectorEtiquetas()
    imgsz = aj.imgsz or modelo["imgsz"]
    log.info("Detector: YOLO %s (umbral %.2f, imgsz %s).", aj.modelo_path.name, modelo["umbral"], imgsz)
    return DetectorYolo(aj.modelo_path, modelo["umbral"], imgsz, aj.dispositivo)


def main() -> None:
    aj = Ajustes()
    api = ClienteApi(aj.api_url, aj.vision_token, aj.camara_id)
    cfg = api.esperar_config()
    origen = aj.fuente or cfg["camara"]["fuente"] or "faja_simulada"
    fuente = crear_fuente(aj, origen)
    detector = crear_detector(aj, cfg, fuente)
    contador = ContadorLinea(cfg["camara"]["linea_conteo"], cfg["camara"]["sentido"])
    clases = {c["indice"]: c for c in cfg["clases"]}

    emisor = Emisor()
    servir(emisor, aj.video_host, aj.video_puerto)
    video_url = aj.video_url_publica
    log.info("Video en http://%s:%s/video.mjpg (fuente: %s).", aj.video_host, aj.video_puerto, fuente.nombre)

    destellos: dict[int, int] = {}
    cuadro_n, t_config, t_latido = 0, time.monotonic(), 0.0
    tiempos: list[float] = []
    ritmo = 1 / getattr(fuente, "fps", 25.0) if not getattr(fuente, "en_vivo", False) else 0.0

    while True:
        inicio = time.monotonic()
        cuadro, verdad = fuente.leer()
        if cuadro is None:
            continue
        cuadro_n += 1
        alto, ancho = cuadro.shape[:2]

        detecciones = detector.detectar(cuadro, verdad)
        for conteo in contador.actualizar(detecciones, cuadro_n, ancho, alto):
            if clases.get(conteo.clase, {}).get("activa", True):
                api.encolar(conteo)
                destellos[conteo.clase] = 6

        dibujar(cuadro, detecciones, contador, clases, destellos)
        destellos = {k: v - 1 for k, v in destellos.items() if v > 1}
        ok, jpeg = cv2.imencode(".jpg", cuadro, [cv2.IMWRITE_JPEG_QUALITY, aj.calidad_jpeg])
        if ok:
            emisor.publicar(jpeg.tobytes())

        ahora = time.monotonic()
        tiempos = (tiempos + [ahora])[-50:]
        if ahora - t_latido >= LATIDO:
            fps = (len(tiempos) - 1) / (tiempos[-1] - tiempos[0]) if len(tiempos) > 1 else 0
            api.latido({"fps": round(fps, 1), "fuente": fuente.nombre, "detector": detector.nombre,
                        "resolucion": [ancho, alto], "video_url": video_url})
            t_latido = ahora
        if ahora - t_config >= REFRESCO_CONFIG:
            try:
                cfg = api.config()
                contador.configurar(cfg["camara"]["linea_conteo"], cfg["camara"]["sentido"])
                clases = {c["indice"]: c for c in cfg["clases"]}
                if cfg["modelo"] and isinstance(detector, DetectorYolo):
                    detector.umbral = cfg["modelo"]["umbral"]
            except Exception as e:  # noqa: BLE001
                log.warning("No se pudo actualizar la configuración: %s", e)
            t_config = ahora

        # Archivos y faja simulada van a su velocidad real, no más rápido.
        if ritmo:
            espera = ritmo - (time.monotonic() - inicio)
            if espera > 0:
                time.sleep(espera)


if __name__ == "__main__":
    main()
