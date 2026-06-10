from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Flask, g, jsonify, request


DEFAULT_DB_PATH = Path(__file__).with_name("labreserva.sqlite3")


def get_database_path() -> str:
    return os.environ.get("LABRESERVA_DB_PATH", str(DEFAULT_DB_PATH))


def create_app() -> Flask:
    flask_app = Flask(__name__)

    init_db()

    @flask_app.teardown_appcontext
    def close_db(error: BaseException | None = None) -> None:
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    @flask_app.get("/health")
    def health() -> tuple[Any, int]:
        return jsonify({"status": "ok"}), 200

    @flask_app.post("/equipamentos")
    def create_equipamento() -> tuple[Any, int]:
        payload = get_json_payload()
        if payload is None:
            return error_response("Corpo da requisição deve ser JSON.", 400)

        nome = payload.get("nome")
        descricao = payload.get("descricao", "")

        if not isinstance(nome, str) or not nome.strip():
            return error_response("Campo 'nome' é obrigatório e não pode ser vazio.", 400)
        if descricao is None:
            descricao = ""
        if not isinstance(descricao, str):
            return error_response("Campo 'descricao' deve ser texto.", 400)

        connection = get_db()
        cursor = connection.execute(
            "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
            (nome.strip(), descricao),
        )
        connection.commit()

        equipamento = fetch_equipamento(cursor.lastrowid)
        return jsonify(equipamento), 201

    @flask_app.get("/equipamentos")
    def list_equipamentos() -> tuple[Any, int]:
        equipamentos = [
            dict(row)
            for row in get_db().execute(
                "SELECT id, nome, descricao FROM equipamentos ORDER BY id"
            ).fetchall()
        ]
        return jsonify(equipamentos), 200

    @flask_app.post("/reservas")
    def create_reserva() -> tuple[Any, int]:
        payload = get_json_payload()
        if payload is None:
            return error_response("Corpo da requisição deve ser JSON.", 400)

        required_fields = ("equipamento_id", "responsavel", "inicio", "fim")
        missing_fields = [field for field in required_fields if field not in payload]
        if missing_fields:
            return error_response(
                "Campos obrigatórios ausentes: " + ", ".join(missing_fields) + ".",
                400,
            )

        equipamento_id = payload.get("equipamento_id")
        responsavel = payload.get("responsavel")
        inicio_value = payload.get("inicio")
        fim_value = payload.get("fim")

        if not isinstance(equipamento_id, int) or isinstance(equipamento_id, bool):
            return error_response("Campo 'equipamento_id' deve ser um inteiro.", 400)
        if not isinstance(responsavel, str) or not responsavel.strip():
            return error_response(
                "Campo 'responsavel' é obrigatório e não pode ser vazio.", 400
            )

        inicio = parse_iso_datetime(inicio_value)
        fim = parse_iso_datetime(fim_value)
        if inicio is None or fim is None:
            return error_response(
                "Campos 'inicio' e 'fim' devem estar em formato ISO 8601.", 400
            )
        if fim <= inicio:
            return error_response("Campo 'fim' deve ser posterior a 'inicio'.", 400)

        connection = get_db()
        equipamento = connection.execute(
            "SELECT id FROM equipamentos WHERE id = ?", (equipamento_id,)
        ).fetchone()
        if equipamento is None:
            return error_response("Equipamento não encontrado.", 404)

        inicio_text = serialize_datetime(inicio)
        fim_text = serialize_datetime(fim)
        overlap = connection.execute(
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
        if overlap is not None:
            return error_response(
                "Já existe reserva ativa sobreposta para este equipamento.", 409
            )

        cursor = connection.execute(
            """
            INSERT INTO reservas (equipamento_id, responsavel, inicio, fim, status)
            VALUES (?, ?, ?, ?, 'ativa')
            """,
            (equipamento_id, responsavel.strip(), inicio_text, fim_text),
        )
        connection.commit()

        reserva = fetch_reserva(cursor.lastrowid)
        return jsonify(reserva), 201

    @flask_app.get("/reservas")
    def list_reservas() -> tuple[Any, int]:
        reservas = [
            dict(row)
            for row in get_db().execute(
                """
                SELECT id, equipamento_id, responsavel, inicio, fim, status
                FROM reservas
                ORDER BY id
                """
            ).fetchall()
        ]
        return jsonify(reservas), 200

    @flask_app.patch("/reservas/<int:reserva_id>/cancelar")
    def cancel_reserva(reserva_id: int) -> tuple[Any, int]:
        connection = get_db()
        reserva = connection.execute(
            """
            SELECT id, equipamento_id, responsavel, inicio, fim, status
            FROM reservas
            WHERE id = ?
            """,
            (reserva_id,),
        ).fetchone()
        if reserva is None:
            return error_response("Reserva não encontrada.", 404)

        connection.execute(
            "UPDATE reservas SET status = 'cancelada' WHERE id = ?", (reserva_id,)
        )
        connection.commit()

        return jsonify(fetch_reserva(reserva_id)), 200

    return flask_app


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        connection = sqlite3.connect(get_database_path())
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def init_db() -> None:
    db_path = Path(get_database_path())
    if db_path.parent:
        db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(db_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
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
        connection.commit()
    finally:
        connection.close()


def get_json_payload() -> dict[str, Any] | None:
    if not request.is_json:
        return None
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None
    return payload


def parse_iso_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed.replace(microsecond=0)


def serialize_datetime(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def fetch_equipamento(equipamento_id: int) -> dict[str, Any]:
    row = get_db().execute(
        "SELECT id, nome, descricao FROM equipamentos WHERE id = ?", (equipamento_id,)
    ).fetchone()
    return dict(row)


def fetch_reserva(reserva_id: int) -> dict[str, Any]:
    row = get_db().execute(
        """
        SELECT id, equipamento_id, responsavel, inicio, fim, status
        FROM reservas
        WHERE id = ?
        """,
        (reserva_id,),
    ).fetchone()
    return dict(row)


def error_response(message: str, status_code: int) -> tuple[Any, int]:
    return jsonify({"error": message}), status_code


app = create_app()
