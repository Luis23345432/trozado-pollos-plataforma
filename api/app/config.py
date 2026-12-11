"""Configuración de la API, leída de variables de entorno o del archivo .env de la raíz."""

from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]


class Ajustes(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://trozado:trozado@localhost:5433/trozado"
    secret_key: str = "solo-para-desarrollo"
    vision_token: str = "solo-para-desarrollo"
    zona_horaria: str = "America/Lima"
    admin_usuario: str = "admin"
    admin_clave: str | None = None

    sap_adaptador: str = "archivo"  # archivo | deshabilitado
    sap_salida_dir: Path = RAIZ / "salidas" / "sap"

    duracion_sesion_horas: int = 12
    cookie_segura: bool = False  # True cuando se sirva por HTTPS
    tareas_fondo: bool = True  # reglas de batch y envío a SAP; las pruebas las desactivan

    @field_validator("sap_salida_dir")
    @classmethod
    def relativa_a_la_raiz(cls, v: Path) -> Path:
        return v if v.is_absolute() else RAIZ / v

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.zona_horaria)


@lru_cache
def ajustes() -> Ajustes:
    return Ajustes()
