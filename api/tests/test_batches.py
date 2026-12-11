from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import batches, conteo, sap
from app.modelos import Batch, Camara, ConteoDiario, EnvioSap

T0 = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)  # 10:00 en Lima


def piezas(n, desde=T0, cada=timedelta(seconds=2), clase=0):
    return [conteo.Pieza(uuid4(), desde + i * cada, i, clase, 0.8) for i in range(n)]


def configurar(db, **campos):
    cfg = batches.config_de_linea(db, 1)
    for k, v in campos.items():
        setattr(cfg, k, v)
    db.commit()
    return cfg


def camara(db):
    return db.get(Camara, 1)


def lista(db):
    return db.scalars(select(Batch).order_by(Batch.id)).all()


def test_codigo_con_formato_de_lote_sap():
    assert batches.formatear_codigo("{AA}{DDD}001{NN}", T0, 1, 2) == "2634400102"
    assert batches.formatear_codigo("L{L}-{AAAA}{MM}{DD}-T{T}-{NNN}", T0, 3, 7, 2) == "L3-20261210-T2-007"


@pytest.mark.parametrize("patron", ["{AAAA}{MM}", "{XX}-{NN}"])
def test_patron_invalido(patron):
    with pytest.raises(batches.ErrorBatch):
        batches.validar_patron(patron)


def test_turno_nocturno():
    horarios = [{"inicio": "06:00", "fin": "14:00"}, {"inicio": "22:00", "fin": "06:00"}]
    # 02:00 en Lima = 07:00 UTC: pertenece al turno 2, que empezó el día anterior.
    numero, inicio, fin = batches.turno_actual(horarios, datetime(2026, 12, 11, 7, 0, tzinfo=UTC))
    assert numero == 2 and fin - inicio == timedelta(hours=8)
    assert batches.turno_actual(horarios, datetime(2026, 12, 11, 20, 0, tzinfo=UTC)) is None  # 15:00


def test_manual_sin_batch_cuenta_igual(db):
    r = conteo.registrar(db, camara(db), piezas(4))
    assert r["nuevas"] == 4 and lista(db) == []
    dia = db.scalar(select(ConteoDiario).where(ConteoDiario.clase_id == 1))
    assert (dia.cantidad, dia.sin_batch) == (4, 4)


def test_reenvio_no_duplica(db):
    lote = piezas(3)
    conteo.registrar(db, camara(db), lote)
    assert conteo.registrar(db, camara(db), lote) == {"nuevas": 0, "repetidas": 3, "ignoradas": 0}


def test_meta_cierra_y_abre_con_pieza(db):
    configurar(db, modo="meta", meta_piezas=5, abrir_con_pieza=True)
    conteo.registrar(db, camara(db), piezas(12))
    b = lista(db)
    assert [x.total for x in b] == [5, 5, 2]
    assert [x.estado for x in b] == ["cerrado", "cerrado", "en_proceso"]
    assert b[0].codigo == "20261210-01" and b[1].codigo == "20261210-02"
    assert db.scalar(select(EnvioSap).where(EnvioSap.batch_id == b[0].id)).estado == "pendiente"


def test_meta_sin_abrir_con_pieza(db):
    configurar(db, modo="meta", meta_piezas=5, abrir_con_pieza=False)
    batches.abrir(db, batches.config_de_linea(db, 1), T0 - timedelta(minutes=1), "manual")
    db.commit()
    conteo.registrar(db, camara(db), piezas(8))
    b = lista(db)
    assert len(b) == 1 and b[0].total == 5 and b[0].estado == "cerrado"


def test_duracion(db):
    configurar(db, modo="duracion", duracion_min=10, abrir_con_pieza=True)
    conteo.registrar(db, camara(db), piezas(3))
    b = lista(db)[0]
    assert b.fin_planificado == T0 + timedelta(minutes=10)
    assert batches.progreso(b, T0 + timedelta(minutes=5))["valor"] == pytest.approx(0.5)
    batches.evaluar(db, 1, T0 + timedelta(minutes=11))
    db.commit()
    db.refresh(b)
    assert (b.estado, b.fin, b.motivo_cierre) == ("cerrado", T0 + timedelta(minutes=10), "duracion")


def test_inactividad(db):
    configurar(db, modo="inactividad", inactividad_min=5)
    conteo.registrar(db, camara(db), piezas(3))
    # una pieza 20 minutos después cierra el batch anterior en su última pieza y abre otro
    conteo.registrar(db, camara(db), piezas(1, desde=T0 + timedelta(minutes=20)))
    b = lista(db)
    assert len(b) == 2 and b[0].fin == T0 + timedelta(seconds=4) and b[0].motivo_cierre == "inactividad"
    assert b[1].estado == "en_proceso"


def test_horario(db):
    configurar(db, modo="horario", horarios=[{"inicio": "06:00", "fin": "14:00"}], id_patron="{AAAA}{MM}{DD}-T{T}-{NN}")
    conteo.registrar(db, camara(db), piezas(2))  # 10:00 en Lima
    b = lista(db)[0]
    assert b.codigo == "20261210-T1-01"
    assert b.fin_planificado == datetime(2026, 12, 10, 19, 0, tzinfo=UTC)
    # fuera del turno no se abre ninguno
    conteo.registrar(db, camara(db), piezas(1, desde=datetime(2026, 12, 10, 21, 0, tzinfo=UTC)))
    assert len(lista(db)) == 1 and lista(db)[0].estado == "cerrado"


def test_codigo_manual_obligatorio(db):
    cfg = configurar(db, id_modo="manual")
    with pytest.raises(batches.ErrorBatch):
        batches.abrir(db, cfg, T0, "manual")
    assert batches.abrir(db, cfg, T0, "manual", codigo="2634400102").codigo == "2634400102"


def test_un_solo_batch_abierto(db):
    cfg = configurar(db)
    batches.abrir(db, cfg, T0, "manual")
    with pytest.raises(batches.ErrorBatch):
        batches.abrir(db, cfg, T0, "manual")


def test_cola_sap_escribe_archivo(db):
    cfg = configurar(db, modo="meta", meta_piezas=4)
    batches.abrir(db, cfg, T0 - timedelta(minutes=1), "manual")
    db.commit()
    conteo.registrar(db, camara(db), piezas(4, clase=4))
    assert sap.procesar_cola(db) == 1
    envio = db.scalar(select(EnvioSap))
    assert envio.estado == "enviado"
    assert envio.payload["total_piezas"] == 4
    assert envio.payload["pollos_equivalentes"] == 1.0  # 4 piernas enteras = 8 piezas = 1 pollo
    assert envio.payload["advertencias"]  # sin material SAP configurado


def test_cola_sap_reintenta(db, monkeypatch):
    cfg = configurar(db, modo="meta", meta_piezas=1)
    batches.abrir(db, cfg, T0 - timedelta(minutes=1), "manual")
    db.commit()
    conteo.registrar(db, camara(db), piezas(1))

    class Falla:
        def enviar(self, payload):
            raise ConnectionError("SAP no responde")

    monkeypatch.setattr(sap, "adaptador", lambda nombre: Falla())
    sap.procesar_cola(db)
    envio = db.scalar(select(EnvioSap))
    assert envio.estado == "error" and envio.intentos == 1 and "SAP no responde" in envio.ultimo_error
    assert sap.procesar_cola(db) == 0  # espera antes de reintentar
