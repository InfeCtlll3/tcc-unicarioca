from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request


app = Flask(__name__)

DEFAULT_DB_PATH = Path(__file__).with_name("labreserva.db")


def get_db_path() -> str:
    return os.environ.get("LABRESERVA_DB_PATH", str(DEFAULT_DB_PATH))


def get_connection() -> sqlite3.Connection:
    db_path = Path(get_db_path())
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def db_session():
    connection = get_connection()
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db() -> None:
    with db_session() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS equipamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                descricao TEXT NOT NULL DEFAULT ''
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS reservas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                equipamento_id INTEGER NOT NULL,
                usuario TEXT NOT NULL,
                inicio TEXT NOT NULL,
                fim TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ativa',
                FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
            )
            """
        )


@app.before_request
def ensure_database() -> None:
    init_db()


def error_response(message: str, status_code: int):
    return jsonify({"erro": message}), status_code


def require_json_object() -> dict[str, Any] | None:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    return data


def parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def equipment_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "nome": row["nome"],
        "descricao": row["descricao"],
    }


def reservation_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "equipamento_id": row["equipamento_id"],
        "usuario": row["usuario"],
        "inicio": row["inicio"],
        "fim": row["fim"],
        "status": row["status"],
    }


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/equipamentos")
def create_equipment():
    data = require_json_object()
    if data is None:
        return error_response("Corpo JSON invalido.", 400)

    nome = data.get("nome")
    descricao = data.get("descricao", "")
    if not isinstance(nome, str) or not nome.strip():
        return error_response("Campo 'nome' e obrigatorio.", 400)
    if descricao is None:
        descricao = ""
    if not isinstance(descricao, str):
        return error_response("Campo 'descricao' deve ser texto.", 400)

    with db_session() as connection:
        cursor = connection.execute(
            "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
            (nome.strip(), descricao.strip()),
        )
        row = connection.execute(
            "SELECT id, nome, descricao FROM equipamentos WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()

    return jsonify(equipment_to_dict(row)), 201


@app.get("/equipamentos")
def list_equipment():
    with db_session() as connection:
        rows = connection.execute(
            "SELECT id, nome, descricao FROM equipamentos ORDER BY id"
        ).fetchall()
    return jsonify({"equipamentos": [equipment_to_dict(row) for row in rows]})


@app.post("/reservas")
def create_reservation():
    data = require_json_object()
    if data is None:
        return error_response("Corpo JSON invalido.", 400)

    equipamento_id = data.get("equipamento_id")
    usuario = data.get("usuario")
    inicio_text = data.get("inicio")
    fim_text = data.get("fim")

    if not isinstance(equipamento_id, int):
        return error_response("Campo 'equipamento_id' e obrigatorio.", 400)
    if not isinstance(usuario, str) or not usuario.strip():
        return error_response("Campo 'usuario' e obrigatorio.", 400)

    inicio = parse_datetime(inicio_text)
    fim = parse_datetime(fim_text)
    if inicio is None or fim is None:
        return error_response("Campos 'inicio' e 'fim' devem ser datas ISO 8601.", 400)
    if fim <= inicio:
        return error_response("Campo 'fim' deve ser posterior a 'inicio'.", 400)

    with db_session() as connection:
        equipment = connection.execute(
            "SELECT id FROM equipamentos WHERE id = ?",
            (equipamento_id,),
        ).fetchone()
        if equipment is None:
            return error_response("Equipamento nao encontrado.", 404)

        overlapping = connection.execute(
            """
            SELECT id FROM reservas
            WHERE equipamento_id = ?
              AND status = 'ativa'
              AND inicio < ?
              AND fim > ?
            LIMIT 1
            """,
            (equipamento_id, fim_text, inicio_text),
        ).fetchone()
        if overlapping is not None:
            return error_response("Reserva sobreposta para este equipamento.", 409)

        cursor = connection.execute(
            """
            INSERT INTO reservas (equipamento_id, usuario, inicio, fim, status)
            VALUES (?, ?, ?, ?, 'ativa')
            """,
            (equipamento_id, usuario.strip(), inicio_text, fim_text),
        )
        row = connection.execute(
            """
            SELECT id, equipamento_id, usuario, inicio, fim, status
            FROM reservas
            WHERE id = ?
            """,
            (cursor.lastrowid,),
        ).fetchone()

    return jsonify(reservation_to_dict(row)), 201


@app.get("/reservas")
def list_reservations():
    with db_session() as connection:
        rows = connection.execute(
            """
            SELECT id, equipamento_id, usuario, inicio, fim, status
            FROM reservas
            ORDER BY id
            """
        ).fetchall()
    return jsonify({"reservas": [reservation_to_dict(row) for row in rows]})


@app.post("/reservas/<int:reserva_id>/cancelar")
@app.delete("/reservas/<int:reserva_id>")
def cancel_reservation(reserva_id: int):
    with db_session() as connection:
        row = connection.execute(
            """
            SELECT id, equipamento_id, usuario, inicio, fim, status
            FROM reservas
            WHERE id = ?
            """,
            (reserva_id,),
        ).fetchone()
        if row is None:
            return error_response("Reserva nao encontrada.", 404)

        if row["status"] != "cancelada":
            connection.execute(
                "UPDATE reservas SET status = 'cancelada' WHERE id = ?",
                (reserva_id,),
            )
            row = connection.execute(
                """
                SELECT id, equipamento_id, usuario, inicio, fim, status
                FROM reservas
                WHERE id = ?
                """,
                (reserva_id,),
            ).fetchone()

    return jsonify(reservation_to_dict(row))


if __name__ == "__main__":
    app.run()
