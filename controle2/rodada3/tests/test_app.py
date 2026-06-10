import sys
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("LABRESERVA_DB_PATH", str(tmp_path / "labreserva.sqlite3"))
    from app import app

    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


def criar_equipamento(client, nome="Microscópio"):
    response = client.post("/equipamentos", json={"nome": nome, "descricao": "Óptico"})
    assert response.status_code == 201
    return response.get_json()


def test_health_retorna_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_cadastra_e_lista_equipamentos(client):
    criado = criar_equipamento(client)

    response = client.get("/equipamentos")

    assert response.status_code == 200
    assert response.get_json() == [criado]


def test_valida_equipamento_sem_nome(client):
    response = client.post("/equipamentos", json={"nome": " "})

    assert response.status_code == 400
    assert "erro" in response.get_json()


def test_cria_lista_e_impede_reserva_sobreposta(client):
    equipamento = criar_equipamento(client)
    payload = {
        "equipamento_id": equipamento["id"],
        "usuario": "Ana",
        "inicio": "2026-06-01T09:00:00",
        "fim": "2026-06-01T10:00:00",
    }

    criada = client.post("/reservas", json=payload)
    conflito = client.post(
        "/reservas",
        json={
            **payload,
            "usuario": "Bruno",
            "inicio": "2026-06-01T09:30:00",
            "fim": "2026-06-01T10:30:00",
        },
    )
    reservas = client.get("/reservas")

    assert criada.status_code == 201
    assert criada.get_json()["status"] == "ativa"
    assert conflito.status_code == 409
    assert len(reservas.get_json()) == 1


def test_permite_reserva_apos_cancelamento(client):
    equipamento = criar_equipamento(client)
    payload = {
        "equipamento_id": equipamento["id"],
        "usuario": "Ana",
        "inicio": "2026-06-01T09:00:00",
        "fim": "2026-06-01T10:00:00",
    }
    reserva = client.post("/reservas", json=payload).get_json()

    cancelada = client.delete(f"/reservas/{reserva['id']}")
    nova = client.post("/reservas", json={**payload, "usuario": "Bruno"})

    assert cancelada.status_code == 200
    assert cancelada.get_json()["status"] == "cancelada"
    assert nova.status_code == 201
    assert nova.get_json()["status"] == "ativa"


def test_valida_periodo_da_reserva(client):
    equipamento = criar_equipamento(client)

    response = client.post(
        "/reservas",
        json={
            "equipamento_id": equipamento["id"],
            "usuario": "Ana",
            "inicio": "2026-06-01T10:00:00",
            "fim": "2026-06-01T09:00:00",
        },
    )

    assert response.status_code == 400
    assert "erro" in response.get_json()
