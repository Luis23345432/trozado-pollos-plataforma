"""Particiones mensuales de conteo_evento.

Cada mes tiene su propia partición (conteo_evento_2026_12, ...). Se crean por adelantado
al iniciar la API y una vez al día, así la partición por defecto queda siempre vacía.
"""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session


def _mes_siguiente(d: date) -> date:
    return date(d.year + d.month // 12, d.month % 12 + 1, 1)


def asegurar_particiones(db: Session, desde: date, hasta: date) -> list[str]:
    """Crea las particiones de los meses entre `desde` y `hasta` (incluidos) que falten."""
    creadas = []
    mes = date(desde.year, desde.month, 1)
    while mes <= hasta:
        siguiente = _mes_siguiente(mes)
        nombre = f"conteo_evento_{mes:%Y_%m}"
        existe = db.execute(text("SELECT to_regclass(:n)"), {"n": nombre}).scalar()
        if existe is None:
            db.execute(
                text(
                    f"CREATE TABLE {nombre} PARTITION OF conteo_evento "
                    f"FOR VALUES FROM ('{mes.isoformat()}') TO ('{siguiente.isoformat()}')"
                )
            )
            creadas.append(nombre)
        mes = siguiente
    db.commit()
    return creadas


def asegurar_particiones_proximas(db: Session, hoy: date, meses: int = 2) -> list[str]:
    hasta = hoy
    for _ in range(meses):
        hasta = _mes_siguiente(hasta)
    return asegurar_particiones(db, hoy, hasta)
