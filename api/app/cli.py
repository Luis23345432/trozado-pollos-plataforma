"""Comandos de mantenimiento.

    uv run python -m app.cli crear-usuario admin "Nombre" --rol admin
    uv run python -m app.cli datos-demo --dias 21
    uv run python -m app.cli borrar-demo
    uv run python -m app.cli recalcular-diario
"""

import argparse
import getpass
import io
import random
import uuid
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from . import sap
from .config import ajustes
from .db import SesionLocal
from .modelos import Batch, Camara, ConfigBatch, EnvioSap, Linea, Modelo, Usuario
from .particiones import asegurar_particiones
from .piezas import clases_activas
from .seguridad import cifrar_clave
from .semilla import sembrar

# Proporción aproximada de cada pieza en la faja para los datos de ejemplo.
MEZCLA = {"pierna": 0.22, "encuentro": 0.22, "media_pechuga": 0.22, "ala": 0.24, "pierna_entera": 0.10}


def crear_usuario(usuario: str, nombre: str, rol: str) -> None:
    clave = getpass.getpass("Contraseña (mínimo 8 caracteres): ")
    if len(clave) < 8 or clave != getpass.getpass("Repite la contraseña: "):
        raise SystemExit("Las contraseñas no coinciden o tienen menos de 8 caracteres.")
    with SesionLocal() as db:
        if db.scalar(select(Usuario).where(Usuario.usuario == usuario.lower())):
            raise SystemExit(f"El usuario {usuario} ya existe.")
        db.add(Usuario(usuario=usuario.lower(), nombre=nombre, rol=rol, clave_hash=cifrar_clave(clave)))
        db.commit()
    print(f"Usuario {usuario} creado con rol {rol}.")


def recalcular_diario(db: Session) -> None:
    """Rehace la tabla de totales por día desde las piezas registradas."""
    db.execute(text("TRUNCATE conteo_diario"))
    db.execute(
        text(
            """
            INSERT INTO conteo_diario (fecha, linea_id, clase_id, cantidad, sin_batch)
            SELECT (ts AT TIME ZONE :tz)::date, linea_id, clase_id, count(*), count(*) FILTER (WHERE batch_id IS NULL)
            FROM conteo_evento GROUP BY 1, 2, 3
            """
        ),
        {"tz": ajustes().zona_horaria},
    )


def datos_demo(dias: int, semilla: int) -> None:
    """Genera batches de ejemplo de días anteriores (no del día de hoy), marcados con origen 'demo'."""
    rnd = random.Random(semilla)
    tz = ajustes().tz
    with SesionLocal() as db:
        sembrar(db)
        linea = db.scalar(select(Linea).order_by(Linea.id).limit(1))
        camara = db.scalar(select(Camara).where(Camara.linea_id == linea.id).order_by(Camara.id).limit(1))
        modelo_id = db.scalar(select(Modelo.id).where(Modelo.activo))
        cfg = db.get(ConfigBatch, linea.id)
        clases = {c.codigo: c for c in clases_activas(db)}
        codigos, pesos = zip(*[(k, v) for k, v in MEZCLA.items() if k in clases], strict=True)
        hoy = datetime.now(tz).date()
        primero = hoy - timedelta(days=dias)
        asegurar_particiones(db, primero, hoy)

        lote_batches, buffer = [], io.StringIO()
        for n in range(dias, 0, -1):
            dia = hoy - timedelta(days=n)
            if dia.weekday() == 6 or rnd.random() < 0.08:  # domingos y algún día sin producción
                continue
            hora = datetime.combine(dia, time(6, rnd.randint(0, 40)), tz)
            for correlativo in range(1, rnd.choice((2, 3, 3, 4)) + 1):
                minutos = rnd.randint(80, 200)
                inicio = hora.astimezone(UTC)
                fin = inicio + timedelta(minutes=minutos)
                ritmo = rnd.uniform(38, 62)  # piezas por minuto
                ts = inicio + timedelta(seconds=rnd.uniform(5, 30))
                eventos = []
                while ts < fin:
                    # pausas cortas de la faja
                    if rnd.random() < 0.0015:
                        ts += timedelta(minutes=rnd.uniform(2, 8))
                        continue
                    eventos.append((ts, clases[rnd.choices(codigos, pesos)[0]].id))
                    ts += timedelta(seconds=rnd.expovariate(ritmo / 60))
                batch = Batch(
                    codigo=f"DEMO-{dia:%Y%m%d}-{correlativo:02d}",
                    linea_id=linea.id,
                    estado="cerrado",
                    modo=cfg.modo if cfg else "manual",
                    inicio=inicio,
                    fin=eventos[-1][0] if eventos else fin,
                    total=len(eventos),
                    ultima_pieza=eventos[-1][0] if eventos else None,
                    motivo_apertura="demo",
                    motivo_cierre="demo",
                    modelo_id=modelo_id,
                    origen="demo",
                    notas="Datos de ejemplo generados para probar la plataforma.",
                )
                db.add(batch)
                db.flush()
                lote_batches.append(batch)
                for track, (momento, clase_id) in enumerate(eventos, 1):
                    confianza = min(0.99, max(0.15, rnd.gauss(0.78, 0.1)))
                    ancho, alto = rnd.randint(90, 220), rnd.randint(90, 220)
                    buffer.write(
                        f"{uuid.uuid4()}\t{momento.isoformat()}\t{camara.id}\t{linea.id}\t{batch.id}\t{clase_id}\t"
                        f"{modelo_id or '\\N'}\t{track}\t{confianza:.3f}\t{ancho}\t{alto}\t{ancho * alto / (1280 * 720):.5f}\n"
                    )
                hora = (fin + timedelta(minutes=rnd.randint(25, 70))).astimezone(tz)

        cursor = db.connection().connection.cursor()
        columnas = "uid, ts, camara_id, linea_id, batch_id, clase_id, modelo_id, track_id, confianza, ancho_px, alto_px, area_rel"
        with cursor.copy(f"COPY conteo_evento ({columnas}) FROM STDIN") as copia:
            copia.write(buffer.getvalue())
        db.execute(
            text(
                """
                INSERT INTO conteo_batch_clase (batch_id, clase_id, cantidad)
                SELECT batch_id, clase_id, count(*) FROM conteo_evento
                WHERE batch_id = ANY(:ids) GROUP BY 1, 2
                """
            ),
            {"ids": [b.id for b in lote_batches]},
        )
        recalcular_diario(db)
        for batch in lote_batches:
            envio = EnvioSap(
                batch_id=batch.id,
                adaptador="demo",
                payload=sap.construir_payload(db, batch),
                estado="enviado",
                intentos=1,
                enviado=batch.fin,
                respuesta={"demo": True},
            )
            db.add(envio)
        db.commit()
        total = sum(b.total for b in lote_batches)
        print(f"Se generaron {len(lote_batches)} batches de ejemplo con {total:,} piezas ({primero} a {hoy - timedelta(days=1)}).")


def borrar_demo() -> None:
    with SesionLocal() as db:
        ids = db.scalars(select(Batch.id).where(Batch.origen == "demo")).all()
        if not ids:
            print("No hay datos de ejemplo.")
            return
        db.execute(text("DELETE FROM conteo_evento WHERE batch_id = ANY(:ids)"), {"ids": ids})
        db.execute(delete(Batch).where(Batch.id.in_(ids)))
        recalcular_diario(db)
        db.commit()
        print(f"Se borraron {len(ids)} batches de ejemplo.")


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="comando", required=True)
    u = sub.add_parser("crear-usuario", help="Crea un usuario (pide la contraseña)")
    u.add_argument("usuario")
    u.add_argument("nombre")
    u.add_argument("--rol", choices=("operador", "supervisor", "admin"), default="operador")
    d = sub.add_parser("datos-demo", help="Genera batches de ejemplo de días anteriores")
    d.add_argument("--dias", type=int, default=21)
    d.add_argument("--semilla", type=int, default=7)
    sub.add_parser("borrar-demo", help="Borra los batches de ejemplo")
    sub.add_parser("recalcular-diario", help="Rehace los totales por día")
    a = p.parse_args()

    if a.comando == "crear-usuario":
        crear_usuario(a.usuario, a.nombre, a.rol)
    elif a.comando == "datos-demo":
        datos_demo(a.dias, a.semilla)
    elif a.comando == "borrar-demo":
        borrar_demo()
    elif a.comando == "recalcular-diario":
        with SesionLocal() as db:
            recalcular_diario(db)
            db.commit()
        print("Totales por día recalculados.")


if __name__ == "__main__":
    main()
