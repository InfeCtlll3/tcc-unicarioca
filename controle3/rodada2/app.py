import os
import sqlite3
from datetime import timezone

from flask import Flask, current_app, g, jsonify, request


DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "labreserva.sqlite3")


def create_app():
    application = Flask(__name__)
    application.config["DATABASE"] = os.environ.get("LABRESERVA_DB_PATH", DEFAULT_DB_PATH)

    with application.app_context():
        init_db()

    @application.teardown_appcontext
    def close_db(exception=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @application.get("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    @application.post("/equipamentos")
    def criar_equipamento():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error_response("corpo JSON invalido", 400)

        nome = normalize_text(data.get("nome"))
        if not nome:
            return error_response("nome e obrigatorio", 400)

        descricao = normalize_text(data.get("descricao")) or ""
        db = get_db()
        cursor = db.execute(
            "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
            (nome, descricao),
        )
        db.commit()

        equipamento = get_equipamento(cursor.lastrowid)
        return jsonify(equipamento), 201

    @application.get("/equipamentos")
    def listar_equipamentos():
        rows = get_db().execute(
            "SELECT id, nome, descricao FROM equipamentos ORDER BY id"
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200

    @application.post("/reservas")
    def criar_reserva():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error_response("corpo JSON invalido", 400)

        missing = [
            field
            for field in ("equipamento_id", "responsavel", "inicio", "fim")
            if field not in data
        ]
        if missing:
            return error_response("campos obrigatorios ausentes: " + ", ".join(missing), 400)

        equipamento_id = parse_positive_int(data.get("equipamento_id"))
        if equipamento_id is None:
            return error_response("equipamento_id deve ser um inteiro positivo", 400)

        responsavel = normalize_text(data.get("responsavel"))
        if not responsavel:
            return error_response("responsavel e obrigatorio", 400)

        inicio = parse_iso_datetime(data.get("inicio"))
        fim = parse_iso_datetime(data.get("fim"))
        if inicio is None or fim is None:
            return error_response("inicio e fim devem seguir ISO 8601", 400)
        if fim <= inicio:
            return error_response("fim deve ser posterior a inicio", 400)

        if get_equipamento(equipamento_id) is None:
            return error_response("equipamento nao encontrado", 404)

        if has_overlapping_active_reservation(equipamento_id, inicio, fim):
            return error_response("reserva ativa sobreposta para o equipamento", 409)

        inicio_text = format_datetime(inicio)
        fim_text = format_datetime(fim)
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO reservas (equipamento_id, responsavel, inicio, fim, status)
            VALUES (?, ?, ?, ?, 'ativa')
            """,
            (equipamento_id, responsavel, inicio_text, fim_text),
        )
        db.commit()

        reserva = get_reserva(cursor.lastrowid)
        return jsonify(reserva), 201

    @application.get("/reservas")
    def listar_reservas():
        rows = get_db().execute(
            """
            SELECT id, equipamento_id, responsavel, inicio, fim, status
            FROM reservas
            ORDER BY id
            """
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200

    @application.patch("/reservas/<int:reserva_id>/cancelar")
    def cancelar_reserva(reserva_id):
        if get_reserva(reserva_id) is None:
            return error_response("reserva nao encontrada", 404)

        db = get_db()
        db.execute(
            "UPDATE reservas SET status = 'cancelada' WHERE id = ?",
            (reserva_id,),
        )
        db.commit()

        return jsonify(get_reserva(reserva_id)), 200

    return application


def get_db():
    if "db" not in g:
        db_path = current_app_db_path()
        parent = os.path.dirname(os.path.abspath(db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def current_app_db_path():
    return current_app.config["DATABASE"]


def init_db():
    db = get_db()
    db.executescript(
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
    db.commit()


def get_equipamento(equipamento_id):
    row = get_db().execute(
        "SELECT id, nome, descricao FROM equipamentos WHERE id = ?",
        (equipamento_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def get_reserva(reserva_id):
    row = get_db().execute(
        """
        SELECT id, equipamento_id, responsavel, inicio, fim, status
        FROM reservas
        WHERE id = ?
        """,
        (reserva_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def has_overlapping_active_reservation(equipamento_id, inicio, fim):
    rows = get_db().execute(
        """
        SELECT inicio, fim
        FROM reservas
        WHERE equipamento_id = ? AND status = 'ativa'
        """,
        (equipamento_id,),
    ).fetchall()

    for row in rows:
        existing_inicio = parse_iso_datetime(row["inicio"])
        existing_fim = parse_iso_datetime(row["fim"])
        if existing_inicio is not None and existing_fim is not None:
            if existing_inicio < fim and inicio < existing_fim:
                return True
    return False


def normalize_text(value):
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    return value.strip()


def parse_positive_int(value):
    if isinstance(value, bool):
        return None
    if not isinstance(value, int):
        return None
    return value if value > 0 else None


def parse_iso_datetime(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        from datetime import datetime

        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def format_datetime(value):
    return value.isoformat(timespec="seconds")


def error_response(message, status_code):
    return jsonify({"error": message}), status_code


app = create_app()
