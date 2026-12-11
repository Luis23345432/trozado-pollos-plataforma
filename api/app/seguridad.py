"""Sesiones con cookie firmada (JWT), roles y token del servicio de visión."""

import hmac
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Cookie, Depends, Header, HTTPException, status
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from .config import ajustes
from .db import sesion
from .modelos import Usuario

COOKIE = "sesion"
_hasher = PasswordHash.recommended()
NIVEL = {"operador": 1, "supervisor": 2, "admin": 3}


def cifrar_clave(clave: str) -> str:
    return _hasher.hash(clave)


def verificar_clave(clave: str, clave_hash: str) -> bool:
    return _hasher.verify(clave, clave_hash)


def crear_token(usuario: Usuario) -> str:
    vence = datetime.now(UTC) + timedelta(hours=ajustes().duracion_sesion_horas)
    return jwt.encode({"sub": str(usuario.id), "exp": vence}, ajustes().secret_key, algorithm="HS256")


def usuario_opcional(
    db: Annotated[Session, Depends(sesion)], sesion_cookie: Annotated[str | None, Cookie(alias=COOKIE)] = None
) -> Usuario | None:
    if not sesion_cookie:
        return None
    try:
        datos = jwt.decode(sesion_cookie, ajustes().secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    usuario = db.get(Usuario, int(datos["sub"]))
    return usuario if usuario and usuario.activo else None


def requiere_rol(rol: str):
    def dependencia(usuario: Annotated[Usuario | None, Depends(usuario_opcional)]) -> Usuario:
        if usuario is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicia sesión para continuar.")
        if NIVEL[usuario.rol] < NIVEL[rol]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Tu usuario no tiene permiso para esta acción.")
        return usuario

    return dependencia


solo_admin = requiere_rol("admin")


def solo_vision(authorization: Annotated[str | None, Header()] = None) -> None:
    esperado = f"Bearer {ajustes().vision_token}"
    if not authorization or not hmac.compare_digest(authorization, esperado):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token del servicio de visión inválido.")
