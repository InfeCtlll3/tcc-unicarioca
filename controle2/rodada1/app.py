import os
import sqlite3
from datetime import datetime

from flask import Flask, g, jsonify, request


DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "labreserva.sqlite")
DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%S"


def create_app():
    flask_app = Flask(__name__)

    @flask_app.teardown_appcontext
    def close_db(_error=None):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    @flask_app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @flask_app.post("/equipamentos")
    def create_equipment():
        data = request_json()
        nome = clean_text(data.get("nome"))
        descricao = clean_text(data.get("descricao"))

        if not nome:
            return error_response("Campo 'nome' e obrigatorio.", 400)

        connection = get_db()
        cursor = connection.execute(
            "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
            (nome, descricao),
        )
        connection.commit()

        return jsonify(equipment_payload(cursor.lastrowid, nome, descricao)), 201

    @flask_app.get("/equipamentos")
    def list_equipment():
        rows = get_db().execute(
            "SELECT id, nome, descricao FROM equipamentos ORDER BY id"
        ).fetchall()
        return jsonify([equipment_payload(row["id"], row["nome"], row["descricao"]) for row in rows])

    @flask_app.post("/reservas")
    def create_reservation():
        data = request_json()
        validation_error = validate_reservation_payload(data)
        if validation_error is not None:
            return validation_error

        equipamento_id = data["equipamento_id"]
        responsavel = clean_text(data.get("responsavel"))
        inicio = normalize_datetime(data["inicio"])
        fim = normalize_datetime(data["fim"])

        connection = get_db()
        equipment = connection.execute(
            "SELECT id FROM equipamentos WHERE id = ?",
            (equipamento_id,),
        ).fetchone()
        if equipment is None:
            return error_response("Equipamento nao encontrado.", 404)

        overlap = connection.execute(
            """
            SELECT id
              FROM reservas
             WHERE equipamento_id = ?
               AND status = 'ativa'
               AND inicio < ?
               AND fim > ?
             LIMIT 1
            """,
            (equipamento_id, fim, inicio),
        ).fetchone()
        if overlap is not None:
            return error_response("Reserva ativa sobreposta para este equipamento.", 409)

        cursor = connection.execute(
            """
            INSERT INTO reservas (equipamento_id, responsavel, inicio, fim, status)
            VALUES (?, ?, ?, ?, 'ativa')
            """,
            (equipamento_id, responsavel, inicio, fim),
        )
        connection.commit()

        reservation = connection.execute(
            "SELECT * FROM reservas WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return jsonify(reservation_payload(reservation)), 201

    @flask_app.get("/reservas")
    def list_reservations():
        rows = get_db().execute("SELECT * FROM reservas ORDER BY id").fetchall()
        return jsonify([reservation_payload(row) for row in rows])

    @flask_app.delete("/reservas/<int:reservation_id>")
    def cancel_reservation(reservation_id):
        connection = get_db()
        reservation = connection.execute(
            "SELECT * FROM reservas WHERE id = ?",
            (reservation_id,),
        ).fetchone()
        if reservation is None:
            return error_response("Reserva nao encontrada.", 404)

        if reservation["status"] != "cancelada":
            connection.execute(
                "UPDATE reservas SET status = 'cancelada' WHERE id = ?",
                (reservation_id,),
            )
            connection.commit()

        updated = connection.execute(
            "SELECT * FROM reservas WHERE id = ?",
            (reservation_id,),
        ).fetchone()
        return jsonify(reservation_payload(updated))

    return flask_app


def get_db():
    if "db" not in g:
        path = os.environ.get("LABRESERVA_DB_PATH", DEFAULT_DB_PATH)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        initialize_schema(connection)
        g.db = connection
    return g.db


def initialize_schema(connection):
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            descricao TEXT
        );

        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipamento_id INTEGER NOT NULL,
            responsavel TEXT NOT NULL,
            inicio TEXT NOT NULL,
            fim TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('ativa', 'cancelada')),
            FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
        );
        """
    )
    connection.commit()


def request_json():
    if not request.is_json:
        return {}
    return request.get_json(silent=True) or {}


def clean_text(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        return ""
    return value.strip()


def validate_reservation_payload(data):
    required_fields = ("equipamento_id", "responsavel", "inicio", "fim")
    missing = [field for field in required_fields if field not in data]
    if missing:
        return error_response(f"Campos obrigatorios ausentes: {', '.join(missing)}.", 400)

    if not isinstance(data["equipamento_id"], int):
        return error_response("Campo 'equipamento_id' deve ser inteiro.", 400)

    if not clean_text(data.get("responsavel")):
        return error_response("Campo 'responsavel' e obrigatorio.", 400)

    inicio = parse_datetime(data.get("inicio"))
    fim = parse_datetime(data.get("fim"))
    if inicio is None or fim is None:
        return error_response("Campos 'inicio' e 'fim' devem estar em ISO 8601.", 400)
    if fim <= inicio:
        return error_response("Campo 'fim' deve ser posterior a 'inicio'.", 400)

    return None


def parse_datetime(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def normalize_datetime(value):
    parsed = parse_datetime(value)
    if parsed is None:
        return value
    return parsed.strftime(DATETIME_FORMAT)


def equipment_payload(equipment_id, nome, descricao):
    return {
        "id": equipment_id,
        "nome": nome,
        "descricao": descricao or "",
    }


def reservation_payload(row):
    return {
        "id": row["id"],
        "equipamento_id": row["equipamento_id"],
        "responsavel": row["responsavel"],
        "inicio": row["inicio"],
        "fim": row["fim"],
        "status": row["status"],
    }


def error_response(message, status_code):
    return jsonify({"erro": message}), status_code


app = create_app()
