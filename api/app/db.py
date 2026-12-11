"""Conexión a PostgreSQL y sesión por petición."""

from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import ajustes

motor = create_engine(ajustes().database_url, pool_pre_ping=True, pool_size=10, max_overflow=10)
SesionLocal = sessionmaker(motor, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def sesion() -> Iterator[Session]:
    with SesionLocal() as db:
        yield db


def notificar(db: Session, linea_id: int) -> None:
    """Avisa a las pantallas en vivo que la línea cambió. Se entrega al hacer commit."""
    db.execute(text("SELECT pg_notify('en_vivo', :carga)"), {"carga": str(linea_id)})
