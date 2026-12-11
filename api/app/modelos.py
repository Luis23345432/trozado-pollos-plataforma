"""Tablas de la base de datos.

Todas las horas se guardan en UTC (timestamptz). Los totales por día usan la fecha
local de la planta (ver ZONA_HORARIA).
"""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

MODOS_BATCH = ("manual", "duracion", "meta", "horario", "inactividad")
ESTADOS_BATCH = ("en_proceso", "cerrado")
ESTADOS_ENVIO = ("pendiente", "enviado", "error")
ROLES = ("operador", "supervisor", "admin")


def _en(valores: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in valores)


class Linea(Base):
    """Una faja de trozado. Cada línea tiene sus cámaras, su configuración de batch y sus batches."""

    __tablename__ = "linea"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), unique=True)
    descripcion: Mapped[str | None] = mapped_column(Text)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    camaras: Mapped[list["Camara"]] = relationship(back_populates="linea", order_by="Camara.id")


class Camara(Base):
    __tablename__ = "camara"

    id: Mapped[int] = mapped_column(primary_key=True)
    linea_id: Mapped[int] = mapped_column(ForeignKey("linea.id"))
    nombre: Mapped[str] = mapped_column(String(80))
    fuente: Mapped[str | None] = mapped_column(Text)  # URL RTSP, ruta de video o "faja_simulada"
    # Línea de conteo: dos puntos en coordenadas relativas (0 a 1) de la imagen.
    conteo_x1: Mapped[float] = mapped_column(Float, default=0.5)
    conteo_y1: Mapped[float] = mapped_column(Float, default=0.0)
    conteo_x2: Mapped[float] = mapped_column(Float, default=0.5)
    conteo_y2: Mapped[float] = mapped_column(Float, default=1.0)
    sentido: Mapped[str] = mapped_column(String(12), default="ambos")
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    ultimo_latido: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estado: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))

    linea: Mapped[Linea] = relationship(back_populates="camaras")

    __table_args__ = (CheckConstraint("sentido IN ('ambos', 'positivo', 'negativo')", name="sentido_valido"),)


class ClasePieza(Base):
    """Tipo de pieza que reconoce el modelo, con su material SAP."""

    __tablename__ = "clase_pieza"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(40), unique=True)
    nombre: Mapped[str] = mapped_column(String(80))
    indice_modelo: Mapped[int] = mapped_column(Integer, unique=True)
    color: Mapped[str] = mapped_column(String(7))
    material_sap: Mapped[str | None] = mapped_column(String(40))
    unidad_sap: Mapped[str] = mapped_column(String(6), default="UN")
    # Cuántas piezas de un pollo cortado en `piezas_por_pollo` representa (la pierna entera vale 2).
    equivale_piezas: Mapped[int] = mapped_column(Integer, default=1)
    orden: Mapped[int] = mapped_column(Integer, default=0)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)


class Ajuste(Base):
    """Ajustes generales clave-valor (por ejemplo, piezas por pollo)."""

    __tablename__ = "ajuste"

    clave: Mapped[str] = mapped_column(String(60), primary_key=True)
    valor: Mapped[dict] = mapped_column(JSONB)


class Modelo(Base):
    __tablename__ = "modelo"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(40))
    sha256: Mapped[str | None] = mapped_column(String(64))
    umbral: Mapped[float] = mapped_column(Float, default=0.15)
    imgsz: Mapped[int] = mapped_column(Integer, default=640)
    activo: Mapped[bool] = mapped_column(Boolean, default=False)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("nombre", "version"),
        Index("un_modelo_activo", "activo", unique=True, postgresql_where=text("activo")),
    )


class ConfigBatch(Base):
    """Cómo se abren, cierran y nombran los batches de una línea. Solo la cambia un admin."""

    __tablename__ = "config_batch"

    linea_id: Mapped[int] = mapped_column(ForeignKey("linea.id"), primary_key=True)
    modo: Mapped[str] = mapped_column(String(12), default="manual")
    duracion_min: Mapped[int | None] = mapped_column(Integer)
    meta_piezas: Mapped[int | None] = mapped_column(Integer)
    inactividad_min: Mapped[int | None] = mapped_column(Integer)
    horarios: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    # Abrir un batch nuevo cuando llega una pieza y no hay ninguno abierto.
    abrir_con_pieza: Mapped[bool] = mapped_column(Boolean, default=False)
    id_modo: Mapped[str] = mapped_column(String(12), default="automatico")
    id_patron: Mapped[str] = mapped_column(String(80), default="{AAAA}{MM}{DD}-{NN}")
    actualizado: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    actualizado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))

    __table_args__ = (
        CheckConstraint(f"modo IN ({_en(MODOS_BATCH)})", name="modo_valido"),
        CheckConstraint("id_modo IN ('automatico', 'manual')", name="id_modo_valido"),
    )


class Batch(Base):
    __tablename__ = "batch"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(60), unique=True)
    linea_id: Mapped[int] = mapped_column(ForeignKey("linea.id"))
    estado: Mapped[str] = mapped_column(String(12), default="en_proceso")
    modo: Mapped[str] = mapped_column(String(12))
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fin_planificado: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    meta_piezas: Mapped[int | None] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer, default=0)
    ultima_pieza: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motivo_apertura: Mapped[str] = mapped_column(String(20))
    motivo_cierre: Mapped[str | None] = mapped_column(String(20))
    abierto_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    cerrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    modelo_id: Mapped[int | None] = mapped_column(ForeignKey("modelo.id"))
    origen: Mapped[str] = mapped_column(String(10), default="planta")  # planta | demo
    notas: Mapped[str | None] = mapped_column(Text)

    linea: Mapped[Linea] = relationship()
    abierto_por: Mapped["Usuario | None"] = relationship(foreign_keys=[abierto_por_id])
    cerrado_por: Mapped["Usuario | None"] = relationship(foreign_keys=[cerrado_por_id])
    envio: Mapped["EnvioSap | None"] = relationship(back_populates="batch")

    __table_args__ = (
        CheckConstraint(f"estado IN ({_en(ESTADOS_BATCH)})", name="estado_valido"),
        CheckConstraint(f"modo IN ({_en(MODOS_BATCH)})", name="modo_valido"),
        CheckConstraint("origen IN ('planta', 'demo')", name="origen_valido"),
        # Una línea tiene como máximo un batch en proceso.
        Index("un_batch_abierto_por_linea", "linea_id", unique=True, postgresql_where=text("estado = 'en_proceso'")),
        Index("ix_batch_linea_inicio", "linea_id", "inicio"),
    )


class ConteoEvento(Base):
    """Una fila por pieza contada. Tabla particionada por mes según `ts`."""

    __tablename__ = "conteo_evento"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    uid: Mapped[UUID] = mapped_column()
    camara_id: Mapped[int] = mapped_column(ForeignKey("camara.id"))
    linea_id: Mapped[int] = mapped_column(ForeignKey("linea.id"))
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("batch.id"))
    clase_id: Mapped[int] = mapped_column(ForeignKey("clase_pieza.id"))
    modelo_id: Mapped[int | None] = mapped_column(ForeignKey("modelo.id"))
    track_id: Mapped[int] = mapped_column(Integer)
    confianza: Mapped[float] = mapped_column(Float)
    # Tamaño de la caja: base para estimar tamaño y peso más adelante.
    ancho_px: Mapped[int | None] = mapped_column(Integer)
    alto_px: Mapped[int | None] = mapped_column(Integer)
    area_rel: Mapped[float | None] = mapped_column(Float)

    __table_args__ = (
        UniqueConstraint("uid", "ts", name="uq_conteo_evento_uid"),
        Index("ix_conteo_evento_batch", "batch_id", "ts"),
        Index("ix_conteo_evento_linea_ts", "linea_id", "ts"),
        {"postgresql_partition_by": "RANGE (ts)"},
    )


class ConteoBatchClase(Base):
    __tablename__ = "conteo_batch_clase"

    batch_id: Mapped[int] = mapped_column(ForeignKey("batch.id", ondelete="CASCADE"), primary_key=True)
    clase_id: Mapped[int] = mapped_column(ForeignKey("clase_pieza.id"), primary_key=True)
    cantidad: Mapped[int] = mapped_column(Integer, default=0)


class ConteoDiario(Base):
    """Piezas por día (fecha local de la planta), línea y clase. Incluye piezas sin batch."""

    __tablename__ = "conteo_diario"

    fecha: Mapped[date] = mapped_column(Date, primary_key=True)
    linea_id: Mapped[int] = mapped_column(ForeignKey("linea.id"), primary_key=True)
    clase_id: Mapped[int] = mapped_column(ForeignKey("clase_pieza.id"), primary_key=True)
    cantidad: Mapped[int] = mapped_column(Integer, default=0)
    sin_batch: Mapped[int] = mapped_column(Integer, default=0)


class EnvioSap(Base):
    """Cola de envíos a SAP (patrón outbox): un registro por batch cerrado."""

    __tablename__ = "envio_sap"

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batch.id", ondelete="CASCADE"), unique=True)
    estado: Mapped[str] = mapped_column(String(12), default="pendiente")
    adaptador: Mapped[str] = mapped_column(String(20))
    payload: Mapped[dict] = mapped_column(JSONB)
    intentos: Mapped[int] = mapped_column(Integer, default=0)
    proximo_intento: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ultimo_error: Mapped[str | None] = mapped_column(Text)
    respuesta: Mapped[dict | None] = mapped_column(JSONB)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    enviado: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    batch: Mapped[Batch] = relationship(back_populates="envio")

    __table_args__ = (
        CheckConstraint(f"estado IN ({_en(ESTADOS_ENVIO)})", name="estado_valido"),
        Index("ix_envio_sap_cola", "estado", "proximo_intento"),
    )


class Usuario(Base):
    __tablename__ = "usuario"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario: Mapped[str] = mapped_column(String(40), unique=True)
    nombre: Mapped[str] = mapped_column(String(120))
    clave_hash: Mapped[str] = mapped_column(Text)
    rol: Mapped[str] = mapped_column(String(12), default="operador")
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (CheckConstraint(f"rol IN ({_en(ROLES)})", name="rol_valido"),)


class Auditoria(Base):
    __tablename__ = "auditoria"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    accion: Mapped[str] = mapped_column(String(40))
    entidad: Mapped[str] = mapped_column(String(40))
    entidad_id: Mapped[str | None] = mapped_column(String(60))
    detalle: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))

    usuario: Mapped[Usuario | None] = relationship()

    __table_args__ = (Index("ix_auditoria_entidad", "entidad", "entidad_id"),)
