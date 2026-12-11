"""Las pruebas usan la base trozado_test (se crea con: createdb trozado_test, ver docs/desarrollo.md)."""

import os
import re
from pathlib import Path

import pytest

_env = (Path(__file__).resolve().parents[2] / ".env")
_url = os.environ.get("DATABASE_URL_PRUEBAS")
if not _url and _env.exists():
    m = re.search(r"^DATABASE_URL=(.+)$", _env.read_text(), re.MULTILINE)
    _url = m and re.sub(r"/[^/]+$", "/trozado_test", m.group(1).strip())
os.environ["DATABASE_URL"] = _url or "postgresql+psycopg://trozado:trozado@localhost:5433/trozado_test"
os.environ["TAREAS_FONDO"] = "false"
os.environ["ADMIN_CLAVE"] = "clave-de-prueba"
os.environ["VISION_TOKEN"] = "token-de-prueba"
os.environ["ZONA_HORARIA"] = "America/Lima"

from alembic.config import Config
from sqlalchemy import text

from alembic import command
from app.config import ajustes
from app.db import SesionLocal, motor
from app.particiones import asegurar_particiones
from app.semilla import sembrar

TABLAS = "conteo_evento, conteo_batch_clase, conteo_diario, envio_sap, auditoria, batch, config_batch, camara, linea, clase_pieza, ajuste, modelo, usuario"


@pytest.fixture(scope="session", autouse=True)
def esquema():
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    command.upgrade(cfg, "head")
    yield
    motor.dispose()


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(ajustes(), "sap_salida_dir", tmp_path / "sap")
    with motor.begin() as c:
        c.execute(text(f"TRUNCATE {TABLAS} RESTART IDENTITY CASCADE"))
    with SesionLocal() as s:
        from datetime import date
        asegurar_particiones(s, date(2026, 1, 1), date(2027, 12, 1))
        sembrar(s)
        yield s
