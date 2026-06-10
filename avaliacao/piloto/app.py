from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request

app = Flask(__name__)


def db_path() -> str:
    return os.getenv("LABRESERVA_DB_PATH", str(Path(__file__).with_name("labreserva.sqlite3")))


def connect() -> sqlite3.Connection:
    database = sqlite3.connect(db_path())
    database.row_factory = sqlite3.Row
    database.execute("PRAGMA foreign_keys = ON")
    database.executescript(
        """
        CREATE TABLE IF NOT EXISTS equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            descricao TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipamento_id INTEGER NOT NULL,
            responsavel TEXT NOT NULL,
            inicio TEXT NOT NULL,
            fim TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ativa',
            FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
        );
        """
    )
    return database


def row_json(row: sqlite3.Row) -> dict[str, object]:
    return dict(row)


@app.get("/health")
def health() -> tuple[object, int]:
    return jsonify({"status": "ok"}), 200


@app.post("/equipamentos")
def create_equipment() -> tuple[object, int]:
    data = request.get_json(silent=True) or {}
    name = data.get("nome")
    if not isinstance(name, str) or not name.strip():
        return jsonify({"erro": "nome obrigatorio"}), 400
    description = data.get("descricao", "")
    if not isinstance(description, str):
        return jsonify({"erro": "descricao invalida"}), 400
    with connect() as database:
        cursor = database.execute("INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)", (name.strip(), description))
        row = database.execute("SELECT * FROM equipamentos WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return jsonify(row_json(row)), 201


@app.get("/equipamentos")
def list_equipment() -> tuple[object, int]:
    with connect() as database:
        rows = database.execute("SELECT * FROM equipamentos ORDER BY id").fetchall()
    return jsonify([row_json(row) for row in rows]), 200


@app.post("/reservas")
def create_reservation() -> tuple[object, int]:
    data = request.get_json(silent=True) or {}
    required = ("equipamento_id", "responsavel", "inicio", "fim")
    if any(field not in data for field in required) or not isinstance(data.get("responsavel"), str) or not data["responsavel"].strip():
        return jsonify({"erro": "campos invalidos"}), 400
    try:
        start = datetime.fromisoformat(data["inicio"])
        end = datetime.fromisoformat(data["fim"])
    except (TypeError, ValueError):
        return jsonify({"erro": "intervalo invalido"}), 400
    if end <= start:
        return jsonify({"erro": "intervalo invalido"}), 400
    with connect() as database:
        if database.execute("SELECT id FROM equipamentos WHERE id = ?", (data["equipamento_id"],)).fetchone() is None:
            return jsonify({"erro": "equipamento inexistente"}), 404
        conflict = database.execute(
            "SELECT id FROM reservas WHERE equipamento_id = ? AND status = 'ativa' AND inicio < ? AND fim > ?",
            (data["equipamento_id"], data["fim"], data["inicio"]),
        ).fetchone()
        if conflict is not None:
            return jsonify({"erro": "conflito"}), 409
        cursor = database.execute(
            "INSERT INTO reservas (equipamento_id, responsavel, inicio, fim) VALUES (?, ?, ?, ?)",
            (data["equipamento_id"], data["responsavel"].strip(), data["inicio"], data["fim"]),
        )
        row = database.execute("SELECT * FROM reservas WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return jsonify(row_json(row)), 201


@app.get("/reservas")
def list_reservations() -> tuple[object, int]:
    with connect() as database:
        rows = database.execute("SELECT * FROM reservas ORDER BY id").fetchall()
    return jsonify([row_json(row) for row in rows]), 200


@app.patch("/reservas/<int:reservation_id>/cancelar")
def cancel_reservation(reservation_id: int) -> tuple[object, int]:
    with connect() as database:
        row = database.execute("SELECT * FROM reservas WHERE id = ?", (reservation_id,)).fetchone()
        if row is None:
            return jsonify({"erro": "reserva inexistente"}), 404
        database.execute("UPDATE reservas SET status = 'cancelada' WHERE id = ?", (reservation_id,))
        row = database.execute("SELECT * FROM reservas WHERE id = ?", (reservation_id,)).fetchone()
    return jsonify(row_json(row)), 200
