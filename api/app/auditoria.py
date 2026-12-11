from sqlalchemy.orm import Session

from .modelos import Auditoria


def auditar(
    db: Session, usuario_id: int | None, accion: str, entidad: str, entidad_id: object, detalle: dict | None = None
) -> None:
    db.add(
        Auditoria(
            usuario_id=usuario_id,
            accion=accion,
            entidad=entidad,
            entidad_id=None if entidad_id is None else str(entidad_id),
            detalle=detalle or {},
        )
    )
