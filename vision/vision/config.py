"""Configuración del servicio de visión (variables de entorno o .env de la raíz)."""

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]


class Ajustes(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", extra="ignore")

    api_url: str = "http://localhost:8000"
    vision_token: str = "solo-para-desarrollo"
    camara_id: int = 1

    # Fuente de video. Vacío = la que está configurada para la cámara en la plataforma.
    # Valores: "faja_simulada", una ruta de video, una URL rtsp:// o el índice de una webcam ("0").
    fuente: str | None = None
    faja_dir: Path | None = None  # carpeta images/<split> de un dataset YOLO, para la faja simulada
    velocidad_faja: float = 170.0  # píxeles por segundo en la faja simulada

    detector: str = "auto"  # auto | yolo | etiquetas
    modelo_path: Path = RAIZ / "vision" / "recursos" / "modelos" / "best.pt"
    imgsz: int | None = None  # tamaño de entrada del modelo; vacío = el del modelo en la plataforma
    dispositivo: str | None = None  # cpu, mps, 0 (GPU NVIDIA)…; vacío = automático

    video_host: str = "127.0.0.1"
    video_puerto: int = 8001
    video_url_publica: str = "/video/video.mjpg"  # ruta del video para el navegador (la web la redirige)
    calidad_jpeg: int = 80

    @field_validator("modelo_path", "faja_dir")
    @classmethod
    def relativa_a_la_raiz(cls, v: Path | None) -> Path | None:
        return v if v is None or v.is_absolute() else RAIZ / v
