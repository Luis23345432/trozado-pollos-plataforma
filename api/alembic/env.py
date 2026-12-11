"""Migraciones de la base de datos. La URL sale de DATABASE_URL (ver app/config.py)."""

from alembic import context
from sqlalchemy import engine_from_config, pool

from app import modelos  # noqa: F401 - registra las tablas
from app.config import ajustes
from app.db import Base

config = context.config
config.set_main_option("sqlalchemy.url", ajustes().database_url.replace("%", "%%"))
target_metadata = Base.metadata


def excluir(objeto, nombre, tipo, reflejado, comparado_con) -> bool:
    # Las particiones mensuales de conteo_evento las crea la API, no las migraciones.
    return not (tipo == "table" and nombre and nombre.startswith("conteo_evento_"))


def run_migrations_offline() -> None:
    context.configure(url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata,
                      literal_binds=True, include_object=excluir)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    conectable = engine_from_config(config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.",
                                    poolclass=pool.NullPool)
    with conectable.connect() as conexion:
        context.configure(connection=conexion, target_metadata=target_metadata, include_object=excluir)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
