import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, g, jsonify, request


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "labreserva.sqlite3"


def create_app():
    app = Flask(__name__)
    app.config["DATABASE"] = os.environ.get("LABRESERVA_DB_PATH", str(DEFAULT_DB_PATH))

    @app.before_request
    def ensure_database():
        init_db()

    @app.teardown_appcontext
    def close_db(error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    @app.post("/equipamentos")
    def create_equipamento():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error_response("JSON invalido", 400)

        nome = clean_text(data.get("nome"))
        descricao = data.get("descricao", "")

        if not nome:
            return error_response("O campo nome e obrigatorio", 400)
        if not isinstance(descricao, str):
            return error_response("O campo descricao deve ser texto", 400)
        descricao = descricao.strip()

        cursor = get_db().execute(
            "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
            (nome, descricao),
        )
        get_db().commit()

        return jsonify({"id": cursor.lastrowid, "nome": nome, "descricao": descricao}), 201

    @app.get("/equipamentos")
    def list_equipamentos():
        rows = get_db().execute(
            "SELECT id, nome, descricao FROM equipamentos ORDER BY id"
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200

    @app.post("/reservas")
    def create_reserva():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error_response("JSON invalido", 400)

        missing = [
            field
            for field in ("equipamento_id", "responsavel", "inicio", "fim")
            if field not in data
        ]
        if missing:
            return error_response("Campos obrigatorios ausentes: " + ", ".join(missing), 400)

        equipamento_id = data.get("equipamento_id")
        if not isinstance(equipamento_id, int) or isinstance(equipamento_id, bool):
            return error_response("O campo equipamento_id deve ser inteiro", 400)

        responsavel = clean_text(data.get("responsavel"))
        if not responsavel:
            return error_response("O campo responsavel e obrigatorio", 400)

        inicio = parse_iso_datetime(data.get("inicio"))
        fim = parse_iso_datetime(data.get("fim"))
        if inicio is None or fim is None:
            return error_response("Os campos inicio e fim devem estar em ISO 8601", 400)
        if (inicio.tzinfo is None) != (fim.tzinfo is None):
            return error_response("Os campos inicio e fim devem usar timezone de forma consistente", 400)
        inicio = normalize_datetime(inicio)
        fim = normalize_datetime(fim)
        if fim <= inicio:
            return error_response("O campo fim deve ser posterior a inicio", 400)

        db = get_db()
        equipamento = db.execute(
            "SELECT id FROM equipamentos WHERE id = ?",
            (equipamento_id,),
        ).fetchone()
        if equipamento is None:
            return error_response("Equipamento inexistente", 404)

        inicio_text = format_datetime(inicio)
        fim_text = format_datetime(fim)
        overlap = db.execute(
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
            return error_response("Reserva ativa sobreposta para o equipamento", 409)

        cursor = db.execute(
            """
            INSERT INTO reservas (equipamento_id, responsavel, inicio, fim, status)
            VALUES (?, ?, ?, ?, 'ativa')
            """,
            (equipamento_id, responsavel, inicio_text, fim_text),
        )
        db.commit()

        return jsonify(
            {
                "id": cursor.lastrowid,
                "equipamento_id": equipamento_id,
                "responsavel": responsavel,
                "inicio": inicio_text,
                "fim": fim_text,
                "status": "ativa",
            }
        ), 201

    @app.get("/reservas")
    def list_reservas():
        rows = get_db().execute(
            """
            SELECT id, equipamento_id, responsavel, inicio, fim, status
            FROM reservas
            ORDER BY id
            """
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200

    @app.patch("/reservas/<int:reserva_id>/cancelar")
    def cancel_reserva(reserva_id):
        db = get_db()
        reserva = db.execute(
            "SELECT id FROM reservas WHERE id = ?",
            (reserva_id,),
        ).fetchone()
        if reserva is None:
            return error_response("Reserva inexistente", 404)

        db.execute(
            "UPDATE reservas SET status = 'cancelada' WHERE id = ?",
            (reserva_id,),
        )
        db.commit()

        row = db.execute(
            """
            SELECT id, equipamento_id, responsavel, inicio, fim, status
            FROM reservas
            WHERE id = ?
            """,
            (reserva_id,),
        ).fetchone()
        return jsonify(dict(row)), 200

    def get_db():
        if "db" not in g:
            database_path = Path(app.config["DATABASE"])
            database_path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(database_path)
            connection.row_factory = sqlite3.Row
            g.db = connection
        return g.db

    def init_db():
        db = get_db()
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS equipamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                descricao TEXT NOT NULL DEFAULT ''
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS reservas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                equipamento_id INTEGER NOT NULL,
                responsavel TEXT NOT NULL,
                inicio TEXT NOT NULL,
                fim TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ativa',
                FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
            )
            """
        )
        db.commit()

    def error_response(message, status_code):
        return jsonify({"erro": message}), status_code

    def clean_text(value):
        if not isinstance(value, str):
            return None
        return value.strip()

    def parse_iso_datetime(value):
        if not isinstance(value, str):
            return None
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return None

    def normalize_datetime(value):
        if value.tzinfo is None:
            return value
        return value.astimezone(timezone.utc)

    def format_datetime(value):
        return value.isoformat()

    return app


app = create_app()
