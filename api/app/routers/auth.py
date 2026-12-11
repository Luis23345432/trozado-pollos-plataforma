from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auditoria import auditar
from ..config import ajustes
from ..db import sesion
from ..modelos import Usuario
from ..seguridad import COOKIE, crear_token, usuario_opcional, verificar_clave

router = APIRouter(prefix="/api/auth", tags=["sesión"])


class Credenciales(BaseModel):
    usuario: str
    clave: str


def usuario_publico(u: Usuario) -> dict:
    return {"id": u.id, "usuario": u.usuario, "nombre": u.nombre, "rol": u.rol}


@router.post("/ingresar")
def ingresar(datos: Credenciales, respuesta: Response, db: Annotated[Session, Depends(sesion)]) -> dict:
    usuario = db.scalar(select(Usuario).where(Usuario.usuario == datos.usuario.strip().lower()))
    if usuario is None or not usuario.activo or not verificar_clave(datos.clave, usuario.clave_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos.")
    respuesta.set_cookie(
        COOKIE,
        crear_token(usuario),
        httponly=True,
        samesite="lax",
        secure=ajustes().cookie_segura,
        max_age=ajustes().duracion_sesion_horas * 3600,
    )
    auditar(db, usuario.id, "ingresar", "usuario", usuario.id)
    db.commit()
    return usuario_publico(usuario)


@router.post("/salir")
def salir(respuesta: Response) -> dict:
    respuesta.delete_cookie(COOKIE)
    return {"ok": True}


@router.get("/yo")
def yo(usuario: Annotated[Usuario | None, Depends(usuario_opcional)]) -> dict | None:
    return usuario_publico(usuario) if usuario else None
