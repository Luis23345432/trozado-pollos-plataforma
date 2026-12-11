"""Reglas de apertura, cierre y nombre de los batches.

Modos (los elige un admin por línea):
  manual       el admin abre y cierra cada batch.
  duracion     el batch se cierra solo al cumplir N minutos.
  meta         el batch se cierra solo al llegar a N piezas.
  horario      un batch por turno: se abre con la primera pieza del turno y se cierra al terminar.
  inactividad  se abre con la primera pieza y se cierra tras N minutos sin piezas.

En duracion y meta, `abrir_con_pieza` decide si el siguiente batch se abre solo al llegar
otra pieza. Las piezas que llegan sin batch abierto se cuentan igual (como "sin batch").
"""

import re
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import sap
from .auditoria import auditar
from .config import ajustes
from .db import notificar
from .modelos import Batch, ConfigBatch, Modelo

TOKENS = {
    "AAAA": "año (2026)",
    "AA": "año corto (26)",
    "MM": "mes (01–12)",
    "DD": "día (01–31)",
    "DDD": "día del año (001–366)",
    "HH": "hora (00–23)",
    "mm": "minuto (00–59)",
    "L": "número de línea",
    "T": "número de turno",
    "NN": "correlativo del día (01, 02…)",
    "NNN": "correlativo del día (001, 002…)",
}
_TOKEN = re.compile(r"\{(\w+)\}")


class ErrorBatch(Exception):
    """Acción de batch no permitida; el mensaje se muestra al usuario."""


def ahora() -> datetime:
    return datetime.now(UTC)


def config_de_linea(db: Session, linea_id: int, bloquear: bool = False) -> ConfigBatch:
    """Configuración de la línea. Con `bloquear`, también sirve de candado: serializa los cambios
    de batch de la línea entre peticiones simultáneas."""
    consulta = select(ConfigBatch).where(ConfigBatch.linea_id == linea_id)
    if bloquear:
        consulta = consulta.with_for_update()
    cfg = db.scalar(consulta)
    if cfg is None:
        cfg = ConfigBatch(linea_id=linea_id, modo="manual", id_modo="automatico", id_patron="{AAAA}{MM}{DD}-{NN}")
        db.add(cfg)
        db.flush()
    return cfg


def batch_abierto(db: Session, linea_id: int) -> Batch | None:
    return db.scalar(select(Batch).where(Batch.linea_id == linea_id, Batch.estado == "en_proceso"))


# Código del batch -------------------------------------------------------------------------------


def validar_patron(patron: str) -> None:
    desconocidos = [t for t in _TOKEN.findall(patron) if t not in TOKENS]
    if desconocidos:
        raise ErrorBatch(f"El patrón usa campos que no existen: {', '.join('{' + t + '}' for t in desconocidos)}.")
    if "{NN}" not in patron and "{NNN}" not in patron:
        raise ErrorBatch("El patrón debe incluir un correlativo, {NN} o {NNN}, para que cada batch tenga un código único.")
    if len(patron) > 60:
        raise ErrorBatch("El patrón es demasiado largo (máximo 60 caracteres).")


def formatear_codigo(patron: str, momento: datetime, linea_id: int, correlativo: int, turno: int | None = None) -> str:
    local = momento.astimezone(ajustes().tz)
    valores = {
        "AAAA": f"{local.year:04d}",
        "AA": f"{local.year % 100:02d}",
        "MM": f"{local.month:02d}",
        "DD": f"{local.day:02d}",
        "DDD": f"{local.timetuple().tm_yday:03d}",
        "HH": f"{local.hour:02d}",
        "mm": f"{local.minute:02d}",
        "L": str(linea_id),
        "T": str(turno or 1),
        "NN": f"{correlativo:02d}",
        "NNN": f"{correlativo:03d}",
    }
    return _TOKEN.sub(lambda m: valores.get(m.group(1), m.group(0)), patron)


def _dia_local_utc(momento: datetime) -> tuple[datetime, datetime]:
    tz = ajustes().tz
    local = momento.astimezone(tz)
    inicio = datetime.combine(local.date(), time(0), tz)
    return inicio.astimezone(UTC), (inicio + timedelta(days=1)).astimezone(UTC)


def generar_codigo(db: Session, cfg: ConfigBatch, momento: datetime, turno: int | None = None) -> str:
    desde, hasta = _dia_local_utc(momento)
    correlativo = 1 + (
        db.scalar(
            select(func.count()).where(Batch.linea_id == cfg.linea_id, Batch.inicio >= desde, Batch.inicio < hasta)
        )
        or 0
    )
    for _ in range(1000):
        codigo = formatear_codigo(cfg.id_patron, momento, cfg.linea_id, correlativo, turno)
        if db.scalar(select(Batch.id).where(Batch.codigo == codigo)) is None:
            return codigo
        correlativo += 1
    raise ErrorBatch("No se encontró un código libre con el patrón actual.")


# Turnos -----------------------------------------------------------------------------------------


def _hora(texto: str) -> time:
    h, m = texto.split(":")
    return time(int(h), int(m))


def validar_horarios(horarios: list[dict]) -> None:
    for i, h in enumerate(horarios, 1):
        try:
            inicio, fin = _hora(h["inicio"]), _hora(h["fin"])
        except (KeyError, ValueError) as e:
            raise ErrorBatch(f"El turno {i} debe tener inicio y fin en formato HH:MM.") from e
        if inicio == fin:
            raise ErrorBatch(f"El turno {i} empieza y termina a la misma hora.")


def turno_actual(horarios: list[dict], momento: datetime) -> tuple[int, datetime, datetime] | None:
    """(número de turno, inicio, fin) del turno que contiene `momento`, o None. Admite turnos nocturnos."""
    tz = ajustes().tz
    local = momento.astimezone(tz)
    for numero, h in enumerate(horarios, 1):
        ini, fin = _hora(h["inicio"]), _hora(h["fin"])
        for dias_atras in (0, 1):
            dia = local.date() - timedelta(days=dias_atras)
            t0 = datetime.combine(dia, ini, tz)
            t1 = datetime.combine(dia + timedelta(days=1 if fin <= ini else 0), fin, tz)
            if t0 <= local < t1:
                return numero, t0.astimezone(UTC), t1.astimezone(UTC)
    return None


# Abrir y cerrar ---------------------------------------------------------------------------------


def abrir(
    db: Session,
    cfg: ConfigBatch,
    momento: datetime,
    motivo: str,
    usuario_id: int | None = None,
    codigo: str | None = None,
    origen: str = "planta",
) -> Batch:
    if batch_abierto(db, cfg.linea_id):
        raise ErrorBatch("Ya hay un batch en proceso en esta línea. Ciérralo antes de abrir otro.")

    fin_planificado, meta, turno = None, None, None
    if cfg.modo == "duracion" and cfg.duracion_min:
        fin_planificado = momento + timedelta(minutes=cfg.duracion_min)
    elif cfg.modo == "meta" and cfg.meta_piezas:
        meta = cfg.meta_piezas
    elif cfg.modo == "horario":
        actual = turno_actual(cfg.horarios, momento)
        if actual:
            turno, _, fin_planificado = actual

    if codigo:
        codigo = codigo.strip()
        if db.scalar(select(Batch.id).where(Batch.codigo == codigo)) is not None:
            raise ErrorBatch(f"Ya existe un batch con el código {codigo}.")
    elif cfg.id_modo == "manual" and motivo == "manual":
        raise ErrorBatch("Escribe el código del batch: la línea está configurada con código manual.")
    else:
        codigo = generar_codigo(db, cfg, momento, turno)

    batch = Batch(
        codigo=codigo,
        linea_id=cfg.linea_id,
        estado="en_proceso",
        modo=cfg.modo,
        inicio=momento,
        fin_planificado=fin_planificado,
        meta_piezas=meta,
        motivo_apertura=motivo,
        abierto_por_id=usuario_id,
        modelo_id=db.scalar(select(Modelo.id).where(Modelo.activo)),
        origen=origen,
    )
    db.add(batch)
    db.flush()
    auditar(db, usuario_id, "abrir_batch", "batch", batch.id, {"codigo": codigo, "motivo": motivo, "modo": cfg.modo})
    notificar(db, cfg.linea_id)
    return batch


def cerrar(db: Session, batch: Batch, momento: datetime, motivo: str, usuario_id: int | None = None) -> Batch:
    if batch.estado != "en_proceso":
        raise ErrorBatch("El batch ya está cerrado.")
    batch.estado = "cerrado"
    batch.fin = max(momento, batch.inicio)
    batch.motivo_cierre = motivo
    batch.cerrado_por_id = usuario_id
    db.flush()
    sap.encolar(db, batch)
    auditar(db, usuario_id, "cerrar_batch", "batch", batch.id, {"codigo": batch.codigo, "motivo": motivo})
    notificar(db, batch.linea_id)
    return batch


# Reglas automáticas -----------------------------------------------------------------------------


def _vencido(batch: Batch, cfg: ConfigBatch, momento: datetime) -> tuple[str, datetime] | None:
    """Si el batch ya debía cerrarse en `momento`, devuelve (motivo, hora de cierre)."""
    if batch.fin_planificado and momento >= batch.fin_planificado:
        return ("horario" if batch.modo == "horario" else "duracion"), batch.fin_planificado
    if batch.meta_piezas and batch.total >= batch.meta_piezas:
        return "meta", batch.ultima_pieza or momento
    if cfg.modo == "inactividad" and cfg.inactividad_min:
        referencia = batch.ultima_pieza or batch.inicio
        if momento - referencia >= timedelta(minutes=cfg.inactividad_min):
            return "inactividad", referencia
    return None


def abre_con_pieza(cfg: ConfigBatch, momento: datetime) -> bool:
    if cfg.modo == "inactividad":
        return True
    if cfg.modo == "horario":
        return turno_actual(cfg.horarios, momento) is not None
    if cfg.modo in ("duracion", "meta"):
        return cfg.abrir_con_pieza
    return False


def evaluar(db: Session, linea_id: int, momento: datetime | None = None) -> Batch | None:
    """Cierra el batch abierto si ya cumplió su regla. Se llama cada pocos segundos."""
    momento = momento or ahora()
    cfg = config_de_linea(db, linea_id, bloquear=True)
    batch = batch_abierto(db, linea_id)
    if batch:
        vencido = _vencido(batch, cfg, momento)
        if vencido:
            return cerrar(db, batch, vencido[1], vencido[0])
    return None


def batch_para_pieza(db: Session, cfg: ConfigBatch, momento: datetime) -> Batch | None:
    """Batch al que pertenece una pieza contada en `momento`; puede cerrar el anterior o abrir uno nuevo."""
    batch = batch_abierto(db, cfg.linea_id)
    if batch:
        vencido = _vencido(batch, cfg, momento)
        if vencido:
            cerrar(db, batch, vencido[1], vencido[0])
            batch = None
    if batch is None and abre_con_pieza(cfg, momento):
        batch = abrir(db, cfg, momento, "automatico")
    return batch


def progreso(batch: Batch, momento: datetime) -> dict | None:
    """Avance del batch para la barra de progreso: por tiempo o por piezas."""
    if batch.meta_piezas:
        valor = batch.total / batch.meta_piezas
        return {"tipo": "piezas", "valor": min(valor, 1.0), "actual": batch.total, "objetivo": batch.meta_piezas}
    if batch.fin_planificado:
        duracion = (batch.fin_planificado - batch.inicio).total_seconds()
        transcurrido = ((batch.fin or momento) - batch.inicio).total_seconds()
        valor = transcurrido / duracion if duracion > 0 else 1.0
        return {
            "tipo": "tiempo",
            "valor": max(0.0, min(valor, 1.0)),
            "actual": round(transcurrido),
            "objetivo": round(duracion),
            "fin_planificado": batch.fin_planificado,
        }
    return None
