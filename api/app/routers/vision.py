"""Endpoints que usa el servicio de visión (protegidos con VISION_TOKEN)."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import conteo
from ..db import sesion
from ..modelos import Camara, ClasePieza, Modelo
from ..seguridad import solo_vision

router = APIRouter(prefix="/api/vision", tags=["visión"], dependencies=[Depends(solo_vision)])


def _camara(db: Session, camara_id: int) -> Camara:
    camara = db.get(Camara, camara_id)
    if camara is None or not camara.activa:
        raise HTTPException(404, f"La cámara {camara_id} no existe o está desactivada.")
    return camara


@router.get("/config/{camara_id}")
def config(camara_id: int, db: Annotated[Session, Depends(sesion)]) -> dict:
    camara = _camara(db, camara_id)
    modelo = db.scalar(select(Modelo).where(Modelo.activo))
    clases = db.scalars(select(ClasePieza).order_by(ClasePieza.orden)).all()
    return {
        "camara": {
            "id": camara.id,
            "linea_id": camara.linea_id,
            "nombre": camara.nombre,
            "fuente": camara.fuente,
            "linea_conteo": [camara.conteo_x1, camara.conteo_y1, camara.conteo_x2, camara.conteo_y2],
            "sentido": camara.sentido,
        },
        "modelo": {"nombre": modelo.nombre, "version": modelo.version, "sha256": modelo.sha256,
                   "umbral": modelo.umbral, "imgsz": modelo.imgsz} if modelo else None,
        "clases": [
            {"indice": c.indice_modelo, "codigo": c.codigo, "nombre": c.nombre, "color": c.color, "activa": c.activa}
            for c in clases
        ],
    }


class Latido(BaseModel):
    camara_id: int
    fps: float | None = None
    fuente: str | None = None
    detector: str | None = None
    resolucion: list[int] | None = None
    video_url: str | None = None


@router.post("/latido")
def latido(datos: Latido, db: Annotated[Session, Depends(sesion)]) -> dict:
    camara = _camara(db, datos.camara_id)
    camara.ultimo_latido = datetime.now(UTC)
    camara.estado = datos.model_dump(exclude={"camara_id"})
    db.commit()
    return {"ok": True}


class PiezaEntrada(BaseModel):
    uid: UUID
    ts: AwareDatetime
    track_id: int
    clase_indice: int
    confianza: float = Field(ge=0, le=1)
    ancho_px: int | None = None
    alto_px: int | None = None
    area_rel: float | None = None


class Lote(BaseModel):
    camara_id: int
    piezas: list[PiezaEntrada] = Field(max_length=5000)


@router.post("/piezas")
def piezas(datos: Lote, db: Annotated[Session, Depends(sesion)]) -> dict:
    camara = _camara(db, datos.camara_id)
    return conteo.registrar(db, camara, [conteo.Pieza(**p.model_dump()) for p in datos.piezas])
