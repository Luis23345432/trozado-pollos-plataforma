from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

VISION = {"authorization": "Bearer token-de-prueba"}


@pytest.fixture
def cliente(db):
    with TestClient(app) as c:
        yield c


def ingresar(c, usuario="admin", clave="clave-de-prueba"):
    return c.post("/api/auth/ingresar", json={"usuario": usuario, "clave": clave})


def test_admin_requerido(cliente):
    assert cliente.post("/api/admin/lineas/1/abrir-batch", json={}).status_code == 401
    assert ingresar(cliente, clave="mala").status_code == 401
    assert ingresar(cliente).status_code == 200
    r = cliente.post("/api/admin/usuarios", json={"usuario": "oper", "nombre": "Operador", "rol": "operador", "clave": "12345678"})
    assert r.status_code == 200
    cliente.post("/api/auth/salir")
    assert ingresar(cliente, "oper", "12345678").status_code == 200
    assert cliente.post("/api/admin/lineas/1/abrir-batch", json={}).status_code == 403


def test_flujo_completo(cliente):
    ingresar(cliente)
    r = cliente.put("/api/admin/lineas/1/config-batch", json={
        "modo": "manual", "id_modo": "automatico", "id_patron": "{AA}{DDD}001{NN}", "horarios": []})
    assert r.status_code == 200, r.text
    assert cliente.put("/api/admin/lineas/1/config-batch", json={
        "modo": "duracion", "id_modo": "automatico", "id_patron": "X-{NN}", "horarios": []}).status_code == 422
    batch = cliente.post("/api/admin/lineas/1/abrir-batch", json={}).json()

    assert cliente.post("/api/vision/piezas", json={"camara_id": 1, "piezas": []}).status_code == 401
    ahora = datetime.now(UTC).isoformat()
    lote = [{"uid": str(uuid4()), "ts": ahora, "track_id": i, "clase_indice": i % 5, "confianza": 0.9} for i in range(10)]
    assert cliente.post("/api/vision/piezas", json={"camara_id": 1, "piezas": lote}, headers=VISION).json()["nuevas"] == 10

    vivo = cliente.get("/api/en-vivo/1").json()
    assert vivo["batch"]["codigo"] == batch["codigo"] and vivo["batch"]["total"] == 10
    assert vivo["hoy"]["total"] == 10

    assert cliente.post(f"/api/admin/batches/{batch['id']}/cerrar").status_code == 200
    assert cliente.patch(f"/api/admin/batches/{batch['id']}", json={"codigo": "2634400199"}).status_code == 200
    detalle = cliente.get(f"/api/batches/{batch['id']}").json()
    assert detalle["codigo"] == "2634400199" and detalle["envio_sap"]["payload"]["batch"] == "2634400199"
    assert [h["accion"] for h in detalle["historial"]] == ["abrir_batch", "cerrar_batch", "editar_batch"]

    with cliente.websocket_connect("/api/ws/en-vivo/1") as ws:
        assert ws.receive_json()["linea"]["id"] == 1

    hoy = datetime.now().date().isoformat()
    lista = cliente.get("/api/batches", params={"q": "26344"}).json()
    assert lista["total_filas"] == 1
    assert "2634400199" in cliente.get("/api/batches.csv").text
    resumen = cliente.get("/api/historico/resumen", params={"desde": hoy, "hasta": hoy}).json()
    assert resumen["total"] == 10
