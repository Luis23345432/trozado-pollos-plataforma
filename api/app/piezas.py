"""Clases de pieza y pollos equivalentes.

Pollos equivalentes = suma de (piezas × equivalencia) / piezas por pollo.
Con el corte en 8 piezas (2 piernas, 2 encuentros, 2 medias pechugas y 2 alas),
la pierna entera vale 2 porque reemplaza a una pierna y un encuentro.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .modelos import Ajuste, ClasePieza

PIEZAS_POR_POLLO = "piezas_por_pollo"


def clases_activas(db: Session) -> list[ClasePieza]:
    return list(db.scalars(select(ClasePieza).where(ClasePieza.activa).order_by(ClasePieza.orden)))


def piezas_por_pollo(db: Session) -> int:
    ajuste = db.get(Ajuste, PIEZAS_POR_POLLO)
    return int(ajuste.valor["valor"]) if ajuste else 8


def pollos_equivalentes(db: Session, por_clase: dict[int, int]) -> float:
    equivalencias = dict(db.execute(select(ClasePieza.id, ClasePieza.equivale_piezas)).all())
    total = sum(cantidad * equivalencias.get(clase_id, 1) for clase_id, cantidad in por_clase.items())
    return total / max(piezas_por_pollo(db), 1)
