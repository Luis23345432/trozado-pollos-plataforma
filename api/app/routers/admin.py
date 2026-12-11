"""Configuración y control de batches. Solo para usuarios con rol admin."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import batches, sap
from ..auditoria import auditar
from ..db import notificar, sesion
from ..modelos import Ajuste, Auditoria, Batch, Camara, ClasePieza, Linea, Modelo, Usuario
from ..piezas import PIEZAS_POR_POLLO, piezas_por_pollo
from ..seguridad import cifrar_clave, solo_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])
Db = Annotated[Session, Depends(sesion)]
Admin = Annotated[Usuario, Depends(solo_admin)]


def _error(e: batches.ErrorBatch) -> HTTPException:
    return HTTPException(409, str(e))


def _linea(db: Session, linea_id: int) -> Linea:
    linea = db.get(Linea, linea_id)
    if linea is None:
        raise HTTPException(404, "La línea no existe.")
    return linea


# Configuración de batch --------------------------------------------------------------------------


class Turno(BaseModel):
    inicio: str = Field(pattern=r"^\d{2}:\d{2}$")
    fin: str = Field(pattern=r"^\d{2}:\d{2}$")


class ConfigEntrada(BaseModel):
    modo: Literal["manual", "duracion", "meta", "horario", "inactividad"]
    duracion_min: int | None = Field(None, ge=1, le=24 * 60)
    meta_piezas: int | None = Field(None, ge=1, le=10_000_000)
    inactividad_min: int | None = Field(None, ge=1, le=24 * 60)
    horarios: list[Turno] = Field(default_factory=list, max_length=6)
    abrir_con_pieza: bool = False
    id_modo: Literal["automatico", "manual"]
    id_patron: str = Field(min_length=1, max_length=60)


def _config_publica(db: Session, linea_id: int) -> dict:
    cfg = batches.config_de_linea(db, linea_id)
    ahora = batches.ahora()
    return {
        "linea_id": cfg.linea_id,
        "modo": cfg.modo,
        "duracion_min": cfg.duracion_min,
        "meta_piezas": cfg.meta_piezas,
        "inactividad_min": cfg.inactividad_min,
        "horarios": cfg.horarios,
        "abrir_con_pieza": cfg.abrir_con_pieza,
        "id_modo": cfg.id_modo,
        "id_patron": cfg.id_patron,
        "actualizado": cfg.actualizado,
        "tokens": batches.TOKENS,
        "ejemplo": batches.formatear_codigo(cfg.id_patron, ahora, linea_id, 1, 1),
    }


@router.get("/lineas/{linea_id}/config-batch")
def ver_config(linea_id: int, db: Db, _: Admin) -> dict:
    _linea(db, linea_id)
    return _config_publica(db, linea_id)


@router.put("/lineas/{linea_id}/config-batch")
def guardar_config(linea_id: int, datos: ConfigEntrada, db: Db, admin: Admin) -> dict:
    _linea(db, linea_id)
    requeridos = {"duracion": "duracion_min", "meta": "meta_piezas", "inactividad": "inactividad_min"}
    campo = requeridos.get(datos.modo)
    if campo and not getattr(datos, campo):
        raise HTTPException(422, "Completa el valor del modo elegido.")
    if datos.modo == "horario" and not datos.horarios:
        raise HTTPException(422, "Agrega al menos un turno.")
    try:
        batches.validar_patron(datos.id_patron)
        batches.validar_horarios([h.model_dump() for h in datos.horarios])
    except batches.ErrorBatch as e:
        raise HTTPException(422, str(e)) from e

    cfg = batches.config_de_linea(db, linea_id, bloquear=True)
    antes = {k: getattr(cfg, k) for k in ConfigEntrada.model_fields}
    for campo_cfg, valor in datos.model_dump().items():
        setattr(cfg, campo_cfg, valor)
    cfg.actualizado_por_id = admin.id
    auditar(db, admin.id, "configurar_batch", "linea", linea_id, {"antes": antes, "despues": datos.model_dump()})
    notificar(db, linea_id)
    db.commit()
    return _config_publica(db, linea_id)


@router.get("/vista-previa-codigo")
def vista_previa(patron: str, _: Admin, linea_id: int = 1) -> dict:
    try:
        batches.validar_patron(patron)
    except batches.ErrorBatch as e:
        return {"valido": False, "mensaje": str(e)}
    ahora = batches.ahora()
    return {"valido": True, "ejemplos": [batches.formatear_codigo(patron, ahora, linea_id, n, 1) for n in (1, 2)]}


# Control de batches ------------------------------------------------------------------------------


class Apertura(BaseModel):
    codigo: str | None = Field(None, max_length=60)


@router.post("/lineas/{linea_id}/abrir-batch")
def abrir_batch(linea_id: int, datos: Apertura, db: Db, admin: Admin) -> dict:
    _linea(db, linea_id)
    cfg = batches.config_de_linea(db, linea_id, bloquear=True)
    try:
        batch = batches.abrir(db, cfg, batches.ahora(), "manual", admin.id, datos.codigo or None)
    except batches.ErrorBatch as e:
        raise _error(e) from e
    db.commit()
    return {"id": batch.id, "codigo": batch.codigo}


@router.post("/batches/{batch_id}/cerrar")
def cerrar_batch(batch_id: int, db: Db, admin: Admin) -> dict:
    batch = db.get(Batch, batch_id)
    if batch is None:
        raise HTTPException(404, "El batch no existe.")
    batches.config_de_linea(db, batch.linea_id, bloquear=True)
    db.refresh(batch)
    try:
        batches.cerrar(db, batch, batches.ahora(), "manual", admin.id)
    except batches.ErrorBatch as e:
        raise _error(e) from e
    db.commit()
    return {"id": batch.id, "codigo": batch.codigo}


class CambioBatch(BaseModel):
    codigo: str | None = Field(None, min_length=1, max_length=60)
    notas: str | None = Field(None, max_length=2000)


@router.patch("/batches/{batch_id}")
def editar_batch(batch_id: int, datos: CambioBatch, db: Db, admin: Admin) -> dict:
    batch = db.get(Batch, batch_id)
    if batch is None:
        raise HTTPException(404, "El batch no existe.")
    cambios = {}
    if datos.codigo and datos.codigo.strip() != batch.codigo:
        if batch.envio and batch.envio.estado == "enviado":
            raise HTTPException(409, "El batch ya se envió a SAP; su código no se puede cambiar.")
        nuevo = datos.codigo.strip()
        if db.scalar(select(Batch.id).where(Batch.codigo == nuevo)) is not None:
            raise HTTPException(409, f"Ya existe un batch con el código {nuevo}.")
        cambios["codigo"] = [batch.codigo, nuevo]
        batch.codigo = nuevo
    if datos.notas is not None and datos.notas != batch.notas:
        cambios["notas"] = [batch.notas, datos.notas]
        batch.notas = datos.notas
    if cambios:
        db.flush()
        if "codigo" in cambios and batch.envio:
            sap.encolar(db, batch)
        auditar(db, admin.id, "editar_batch", "batch", batch.id, cambios)
        notificar(db, batch.linea_id)
        db.commit()
    return {"id": batch.id, "codigo": batch.codigo, "notas": batch.notas}


@router.post("/batches/{batch_id}/reenviar-sap")
def reenviar_sap(batch_id: int, db: Db, admin: Admin) -> dict:
    batch = db.get(Batch, batch_id)
    if batch is None:
        raise HTTPException(404, "El batch no existe.")
    if batch.estado != "cerrado":
        raise HTTPException(409, "Solo se envían a SAP los batches cerrados.")
    envio = sap.encolar(db, batch)
    if envio is None:
        raise HTTPException(409, "El envío a SAP está deshabilitado (SAP_ADAPTADOR=deshabilitado).")
    auditar(db, admin.id, "reenviar_sap", "batch", batch.id)
    db.commit()
    sap.procesar_cola(db)
    db.refresh(envio)
    return {"estado": envio.estado, "ultimo_error": envio.ultimo_error}


# Piezas ------------------------------------------------------------------------------------------


class ClaseEntrada(BaseModel):
    id: int
    nombre: str = Field(min_length=1, max_length=80)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    material_sap: str | None = Field(None, max_length=40)
    unidad_sap: str = Field("UN", min_length=1, max_length=6)
    equivale_piezas: int = Field(ge=1, le=8)
    activa: bool = True

    @field_validator("material_sap")
    @classmethod
    def vacio_es_nulo(cls, v: str | None) -> str | None:
        return v.strip() or None if v else None


class PiezasEntrada(BaseModel):
    piezas_por_pollo: int = Field(ge=1, le=40)
    clases: list[ClaseEntrada]


def _piezas_publicas(db: Session) -> dict:
    clases = db.scalars(select(ClasePieza).order_by(ClasePieza.orden)).all()
    return {
        "piezas_por_pollo": piezas_por_pollo(db),
        "clases": [
            {
                "id": c.id,
                "codigo": c.codigo,
                "nombre": c.nombre,
                "indice_modelo": c.indice_modelo,
                "color": c.color,
                "material_sap": c.material_sap,
                "unidad_sap": c.unidad_sap,
                "equivale_piezas": c.equivale_piezas,
                "activa": c.activa,
            }
            for c in clases
        ],
    }


@router.get("/piezas")
def ver_piezas(db: Db, _: Admin) -> dict:
    return _piezas_publicas(db)


@router.put("/piezas")
def guardar_piezas(datos: PiezasEntrada, db: Db, admin: Admin) -> dict:
    for entrada in datos.clases:
        clase = db.get(ClasePieza, entrada.id)
        if clase is None:
            raise HTTPException(404, f"La pieza {entrada.id} no existe.")
        for campo, valor in entrada.model_dump(exclude={"id"}).items():
            setattr(clase, campo, valor)
    ajuste = db.get(Ajuste, PIEZAS_POR_POLLO) or Ajuste(clave=PIEZAS_POR_POLLO)
    ajuste.valor = {"valor": datos.piezas_por_pollo}
    db.merge(ajuste)
    auditar(db, admin.id, "configurar_piezas", "clase_pieza", None, datos.model_dump())
    db.commit()
    return _piezas_publicas(db)


# Cámaras y modelo --------------------------------------------------------------------------------


class CamaraEntrada(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    fuente: str | None = Field(None, max_length=500)
    linea_conteo: list[float] = Field(min_length=4, max_length=4)
    sentido: Literal["ambos", "positivo", "negativo"]

    @field_validator("linea_conteo")
    @classmethod
    def en_rango(cls, v: list[float]) -> list[float]:
        if any(not 0 <= x <= 1 for x in v):
            raise ValueError("Las coordenadas de la línea de conteo van de 0 a 1.")
        if (v[0], v[1]) == (v[2], v[3]):
            raise ValueError("Los dos puntos de la línea de conteo son iguales.")
        return v


def _camara_publica(c: Camara) -> dict:
    return {
        "id": c.id,
        "linea_id": c.linea_id,
        "nombre": c.nombre,
        "fuente": c.fuente,
        "linea_conteo": [c.conteo_x1, c.conteo_y1, c.conteo_x2, c.conteo_y2],
        "sentido": c.sentido,
        "activa": c.activa,
        "estado": c.estado,
        "ultimo_latido": c.ultimo_latido,
    }


@router.get("/camaras")
def ver_camaras(db: Db, _: Admin) -> list[dict]:
    return [_camara_publica(c) for c in db.scalars(select(Camara).order_by(Camara.id))]


@router.put("/camaras/{camara_id}")
def guardar_camara(camara_id: int, datos: CamaraEntrada, db: Db, admin: Admin) -> dict:
    camara = db.get(Camara, camara_id)
    if camara is None:
        raise HTTPException(404, "La cámara no existe.")
    camara.nombre = datos.nombre
    camara.fuente = datos.fuente
    camara.conteo_x1, camara.conteo_y1, camara.conteo_x2, camara.conteo_y2 = datos.linea_conteo
    camara.sentido = datos.sentido
    auditar(db, admin.id, "configurar_camara", "camara", camara.id, datos.model_dump())
    db.commit()
    return _camara_publica(camara)


class ModeloEntrada(BaseModel):
    umbral: float = Field(ge=0.01, le=0.95)


@router.get("/modelo")
def ver_modelo(db: Db, _: Admin) -> dict | None:
    m = db.scalar(select(Modelo).where(Modelo.activo))
    return {"id": m.id, "nombre": m.nombre, "version": m.version, "sha256": m.sha256, "umbral": m.umbral,
            "imgsz": m.imgsz} if m else None


@router.put("/modelo")
def guardar_modelo(datos: ModeloEntrada, db: Db, admin: Admin) -> dict | None:
    m = db.scalar(select(Modelo).where(Modelo.activo))
    if m is None:
        raise HTTPException(404, "No hay un modelo activo.")
    auditar(db, admin.id, "configurar_modelo", "modelo", m.id, {"umbral": [m.umbral, datos.umbral]})
    m.umbral = datos.umbral
    db.commit()
    return ver_modelo(db, admin)


# Usuarios ----------------------------------------------------------------------------------------


class UsuarioNuevo(BaseModel):
    usuario: str = Field(min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9._-]+$")
    nombre: str = Field(min_length=1, max_length=120)
    rol: Literal["operador", "supervisor", "admin"]
    clave: str = Field(min_length=8, max_length=200)


class UsuarioCambio(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=120)
    rol: Literal["operador", "supervisor", "admin"] | None = None
    activo: bool | None = None
    clave: str | None = Field(None, min_length=8, max_length=200)


def _usuario_publico(u: Usuario) -> dict:
    return {"id": u.id, "usuario": u.usuario, "nombre": u.nombre, "rol": u.rol, "activo": u.activo, "creado": u.creado}


@router.get("/usuarios")
def ver_usuarios(db: Db, _: Admin) -> list[dict]:
    return [_usuario_publico(u) for u in db.scalars(select(Usuario).order_by(Usuario.usuario))]


@router.post("/usuarios")
def crear_usuario(datos: UsuarioNuevo, db: Db, admin: Admin) -> dict:
    nombre_usuario = datos.usuario.lower()
    if db.scalar(select(Usuario.id).where(Usuario.usuario == nombre_usuario)):
        raise HTTPException(409, f"El usuario {nombre_usuario} ya existe.")
    u = Usuario(usuario=nombre_usuario, nombre=datos.nombre, rol=datos.rol, clave_hash=cifrar_clave(datos.clave))
    db.add(u)
    db.flush()
    auditar(db, admin.id, "crear_usuario", "usuario", u.id, {"usuario": u.usuario, "rol": u.rol})
    db.commit()
    return _usuario_publico(u)


@router.patch("/usuarios/{usuario_id}")
def editar_usuario(usuario_id: int, datos: UsuarioCambio, db: Db, admin: Admin) -> dict:
    u = db.get(Usuario, usuario_id)
    if u is None:
        raise HTTPException(404, "El usuario no existe.")
    if u.id == admin.id and (datos.activo is False or (datos.rol and datos.rol != "admin")):
        raise HTTPException(409, "No puedes quitarte el rol de admin ni desactivar tu propio usuario.")
    cambios = datos.model_dump(exclude_none=True, exclude={"clave"})
    for campo, valor in cambios.items():
        setattr(u, campo, valor)
    if datos.clave:
        u.clave_hash = cifrar_clave(datos.clave)
        cambios["clave"] = "cambiada"
    auditar(db, admin.id, "editar_usuario", "usuario", u.id, cambios)
    db.commit()
    return _usuario_publico(u)


@router.get("/auditoria")
def ver_auditoria(db: Db, _: Admin, limite: int = 100) -> list[dict]:
    filas = db.scalars(select(Auditoria).order_by(Auditoria.ts.desc()).limit(min(limite, 500)))
    return [
        {"ts": a.ts, "usuario": a.usuario.nombre if a.usuario else "Sistema", "accion": a.accion,
         "entidad": a.entidad, "entidad_id": a.entidad_id, "detalle": a.detalle}
        for a in filas
    ]


@router.get("/estado-sap")
def estado_sap(_: Admin) -> dict:
    from ..config import ajustes

    return {"adaptador": ajustes().sap_adaptador, "salida": str(ajustes().sap_salida_dir), "hora": datetime.now(UTC)}
