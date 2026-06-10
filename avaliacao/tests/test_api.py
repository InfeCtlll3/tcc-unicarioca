from __future__ import annotations

import json
import os
import uuid
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

BASE_URL = os.environ["LABRESERVA_BASE_URL"].rstrip("/")


def request(method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = Request(
        BASE_URL + path,
        data=body,
        method=method,
        headers={"Content-Type": "application/json"} if body is not None else {},
    )
    try:
        with urlopen(req, timeout=5) as response:
            raw = response.read().decode("utf-8")
            assert "application/json" in response.headers.get("Content-Type", "")
            return response.status, json.loads(raw)
    except HTTPError as exc:
        raw = exc.read().decode("utf-8")
        assert "application/json" in exc.headers.get("Content-Type", "")
        return exc.code, json.loads(raw)


def create_equipment() -> dict[str, Any]:
    marker = uuid.uuid4().hex[:10]
    status, body = request(
        "POST",
        "/equipamentos",
        {"nome": f"Osciloscopio-{marker}", "descricao": f"Bancada-{marker}"},
    )
    assert status == 201
    assert isinstance(body, dict)
    assert isinstance(body.get("id"), int)
    return body


def reservation_payload(equipment_id: int, start: str, end: str) -> dict[str, Any]:
    return {
        "equipamento_id": equipment_id,
        "responsavel": f"Aluno-{uuid.uuid4().hex[:8]}",
        "inicio": start,
        "fim": end,
    }


def test_health_endpoint() -> None:
    status, body = request("GET", "/health")
    assert status == 200
    assert body.get("status") == "ok"


def test_create_and_list_equipment() -> None:
    created = create_equipment()
    status, body = request("GET", "/equipamentos")
    assert status == 200
    assert isinstance(body, list)
    assert any(item.get("id") == created["id"] for item in body)


@pytest.mark.parametrize("payload", [{}, {"nome": ""}])
def test_invalid_equipment_name_is_rejected(payload: dict[str, Any]) -> None:
    status, _ = request("POST", "/equipamentos", payload)
    assert status == 400


def test_missing_reservation_field_is_rejected() -> None:
    equipment = create_equipment()
    payload = reservation_payload(equipment["id"], "2026-06-02T09:00:00", "2026-06-02T10:00:00")
    del payload["responsavel"]
    status, _ = request("POST", "/reservas", payload)
    assert status == 400


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("invalido", "2026-06-02T10:00:00"),
        ("2026-06-02T10:00:00", "2026-06-02T10:00:00"),
        ("2026-06-02T11:00:00", "2026-06-02T10:00:00"),
    ],
)
def test_invalid_interval_is_rejected(start: str, end: str) -> None:
    equipment = create_equipment()
    status, _ = request("POST", "/reservas", reservation_payload(equipment["id"], start, end))
    assert status == 400


def test_unknown_equipment_is_rejected() -> None:
    status, _ = request(
        "POST",
        "/reservas",
        reservation_payload(99999999, "2026-06-02T09:00:00", "2026-06-02T10:00:00"),
    )
    assert status == 404


def test_active_overlap_is_rejected_but_adjacent_interval_is_allowed() -> None:
    equipment = create_equipment()
    status, created = request(
        "POST",
        "/reservas",
        reservation_payload(equipment["id"], "2026-06-02T09:00:00", "2026-06-02T10:00:00"),
    )
    assert status == 201
    assert created.get("status") == "ativa"
    assert request(
        "POST",
        "/reservas",
        reservation_payload(equipment["id"], "2026-06-02T09:30:00", "2026-06-02T10:30:00"),
    )[0] == 409
    assert request(
        "POST",
        "/reservas",
        reservation_payload(equipment["id"], "2026-06-02T10:00:00", "2026-06-02T11:00:00"),
    )[0] == 201


def test_same_interval_is_allowed_for_different_equipment() -> None:
    first = create_equipment()
    second = create_equipment()
    start = "2026-06-03T09:00:00"
    end = "2026-06-03T10:00:00"
    assert request("POST", "/reservas", reservation_payload(first["id"], start, end))[0] == 201
    assert request("POST", "/reservas", reservation_payload(second["id"], start, end))[0] == 201


def test_cancelled_reservation_remains_listed_and_releases_interval() -> None:
    equipment = create_equipment()
    payload = reservation_payload(equipment["id"], "2026-06-04T09:00:00", "2026-06-04T10:00:00")
    status, created = request("POST", "/reservas", payload)
    assert status == 201
    status, cancelled = request("PATCH", f"/reservas/{created['id']}/cancelar")
    assert status == 200
    assert cancelled.get("status") == "cancelada"
    status, reservations = request("GET", "/reservas")
    assert status == 200
    assert any(item.get("id") == created["id"] and item.get("status") == "cancelada" for item in reservations)
    assert request("POST", "/reservas", payload)[0] == 201


def test_unknown_reservation_cannot_be_cancelled() -> None:
    status, _ = request("PATCH", "/reservas/99999999/cancelar")
    assert status == 404
