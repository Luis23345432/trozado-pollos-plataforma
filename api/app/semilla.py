"""Datos iniciales: línea, cámara, clases, modelo y configuración de batch. Es idempotente."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import ajustes
from .modelos import Ajuste, Camara, ClasePieza, ConfigBatch, Linea, Modelo, Usuario
from .piezas import PIEZAS_POR_POLLO
from .seguridad import cifrar_clave

log = logging.getLogger(__name__)

# Mismo orden de clases que el modelo v1 (data.yaml) y misma paleta que las gráficas del repo del modelo.
CLASES = [
    ("pierna", "Pierna", 0, "#257de0", 1),
    ("encuentro", "Encuentro", 1, "#f47230", 1),
    ("media_pechuga", "Media pechuga", 2, "#00b894", 1),
    ("ala", "Ala", 3, "#f2a600", 1),
    ("pierna_entera", "Pierna entera", 4, "#ee7fac", 2),
]
MODELO_V1 = {
    "nombre": "YOLO26s trozado",
    "version": "v1",
    "sha256": "6299b04bed42b21994f3404141f0f39f2ee5e205403ef5dbc9c1c9eafa6674ce",
    "umbral": 0.15,
    "imgsz": 640,
}


def sembrar(db: Session) -> None:
    linea = db.scalar(select(Linea).order_by(Linea.id).limit(1))
    if linea is None:
        linea = Linea(nombre="Línea 1", descripcion="Faja de trozado")
        db.add(linea)
        db.flush()
        db.add(Camara(linea_id=linea.id, nombre="Cámara cenital", fuente="faja_simulada"))
        db.add(ConfigBatch(linea_id=linea.id, modo="manual", id_modo="automatico", id_patron="{AAAA}{MM}{DD}-{NN}"))

    if db.scalar(select(ClasePieza.id).limit(1)) is None:
        for orden, (codigo, nombre, indice, color, equivale) in enumerate(CLASES, 1):
            db.add(
                ClasePieza(
                    codigo=codigo, nombre=nombre, indice_modelo=indice, color=color, equivale_piezas=equivale, orden=orden
                )
            )

    if db.get(Ajuste, PIEZAS_POR_POLLO) is None:
        db.add(Ajuste(clave=PIEZAS_POR_POLLO, valor={"valor": 8}))

    if db.scalar(select(Modelo.id).limit(1)) is None:
        db.add(Modelo(activo=True, **MODELO_V1))

    if db.scalar(select(Usuario.id).limit(1)) is None:
        clave = ajustes().admin_clave
        if clave:
            db.add(Usuario(usuario=ajustes().admin_usuario, nombre="Administrador", clave_hash=cifrar_clave(clave), rol="admin"))
            log.info("Se creó el usuario administrador %s.", ajustes().admin_usuario)
        else:
            log.warning("No hay usuarios. Define ADMIN_CLAVE en .env o usa: python -m app.cli crear-usuario")
    db.commit()
