import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, g, jsonify, request


DEFAULT_DB_PATH = Path(__file__).with_name("labreserva.sqlite3")
DATETIME_FORMAT_HINT = "Use ISO 8601, por exemplo: 2026-05-28T14:00:00."


def create_app():
    app = Flask(__name__)
    app.config["DATABASE"] = os.environ.get("LABRESERVA_DB_PATH", str(DEFAULT_DB_PATH))

    @app.before_request
    def ensure_database():
        init_db()

    @app.teardown_appcontext
    def close_connection(_exception=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    @app.post("/equipamentos")
    def criar_equipamento():
        payload = get_json_payload()
        if payload is None:
            return error_response("Corpo da requisicao deve ser JSON.", 400)

        nome = normalize_text(payload.get("nome"))
        descricao = normalize_text(payload.get("descricao")) if "descricao" in payload else None

        if not nome:
            return error_response("Campo 'nome' e obrigatorio.", 400)

        try:
            cursor = get_db().execute(
                "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
                (nome, descricao),
            )
            get_db().commit()
        except sqlite3.IntegrityError:
            return error_response("Ja existe equipamento com este nome.", 409)

        equipamento = fetch_equipamento(cursor.lastrowid)
        return jsonify(equipamento), 201

    @app.get("/equipamentos")
    def listar_equipamentos():
        rows = get_db().execute(
            """
            SELECT id, nome, descricao, criado_em
            FROM equipamentos
            ORDER BY id
            """
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200

    @app.post("/reservas")
    def criar_reserva():
        payload = get_json_payload()
        if payload is None:
            return error_response("Corpo da requisicao deve ser JSON.", 400)

        equipamento_id = payload.get("equipamento_id")
        usuario = normalize_text(
            payload.get("usuario")
            or payload.get("responsavel")
            or payload.get("solicitante")
        )
        inicio_raw = payload.get("inicio")
        fim_raw = payload.get("fim")

        if not isinstance(equipamento_id, int) or equipamento_id <= 0:
            return error_response("Campo 'equipamento_id' deve ser um inteiro positivo.", 400)
        if not usuario:
            return error_response("Campo 'usuario' e obrigatorio.", 400)

        inicio, inicio_error = parse_datetime(inicio_raw, "inicio")
        if inicio_error:
            return error_response(inicio_error, 400)
        fim, fim_error = parse_datetime(fim_raw, "fim")
        if fim_error:
            return error_response(fim_error, 400)
        if inicio >= fim:
            return error_response("Campo 'fim' deve ser posterior a 'inicio'.", 400)

        if fetch_equipamento(equipamento_id) is None:
            return error_response("Equipamento nao encontrado.", 404)

        if has_overlapping_reservation(equipamento_id, inicio, fim):
            return error_response("Equipamento ja possui reserva ativa sobreposta neste periodo.", 409)

        cursor = get_db().execute(
            """
            INSERT INTO reservas (equipamento_id, usuario, inicio, fim, status)
            VALUES (?, ?, ?, ?, 'ativa')
            """,
            (equipamento_id, usuario, serialize_datetime(inicio), serialize_datetime(fim)),
        )
        get_db().commit()

        return jsonify(fetch_reserva(cursor.lastrowid)), 201

    @app.get("/reservas")
    def listar_reservas():
        equipamento_id = request.args.get("equipamento_id")
        status = request.args.get("status")

        query = """
            SELECT r.id, r.equipamento_id, e.nome AS equipamento_nome, r.usuario,
                   r.inicio, r.fim, r.status, r.criado_em, r.cancelado_em
            FROM reservas r
            JOIN equipamentos e ON e.id = r.equipamento_id
        """
        clauses = []
        params = []

        if equipamento_id is not None:
            try:
                parsed_id = int(equipamento_id)
            except ValueError:
                return error_response("Parametro 'equipamento_id' deve ser um inteiro.", 400)
            clauses.append("r.equipamento_id = ?")
            params.append(parsed_id)

        if status is not None:
            status = normalize_text(status)
            if status not in {"ativa", "cancelada"}:
                return error_response("Parametro 'status' deve ser 'ativa' ou 'cancelada'.", 400)
            clauses.append("r.status = ?")
            params.append(status)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY r.inicio, r.id"

        rows = get_db().execute(query, params).fetchall()
        return jsonify([dict(row) for row in rows]), 200

    @app.post("/reservas/<int:reserva_id>/cancelar")
    def cancelar_reserva_post(reserva_id):
        return cancelar_reserva(reserva_id)

    @app.patch("/reservas/<int:reserva_id>/cancelar")
    def cancelar_reserva_patch(reserva_id):
        return cancelar_reserva(reserva_id)

    @app.delete("/reservas/<int:reserva_id>")
    def cancelar_reserva_delete(reserva_id):
        return cancelar_reserva(reserva_id)

    def cancelar_reserva(reserva_id):
        reserva = fetch_reserva(reserva_id)
        if reserva is None:
            return error_response("Reserva nao encontrada.", 404)
        if reserva["status"] == "cancelada":
            return error_response("Reserva ja esta cancelada.", 409)

        get_db().execute(
            """
            UPDATE reservas
            SET status = 'cancelada', cancelado_em = ?
            WHERE id = ?
            """,
            (serialize_datetime(datetime.now(timezone.utc)), reserva_id),
        )
        get_db().commit()

        return jsonify(fetch_reserva(reserva_id)), 200

    def get_db():
        if "db" not in g:
            db_path = Path(app.config["DATABASE"])
            if db_path.parent:
                db_path.parent.mkdir(parents=True, exist_ok=True)
            g.db = sqlite3.connect(db_path)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    def init_db():
        db = get_db()
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS equipamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL UNIQUE,
                descricao TEXT,
                criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS reservas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                equipamento_id INTEGER NOT NULL,
                usuario TEXT NOT NULL,
                inicio TEXT NOT NULL,
                fim TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('ativa', 'cancelada')),
                criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                cancelado_em TEXT,
                FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
            );

            CREATE INDEX IF NOT EXISTS idx_reservas_equipamento_periodo
            ON reservas (equipamento_id, inicio, fim, status);
            """
        )
        db.commit()

    def fetch_equipamento(equipamento_id):
        row = get_db().execute(
            """
            SELECT id, nome, descricao, criado_em
            FROM equipamentos
            WHERE id = ?
            """,
            (equipamento_id,),
        ).fetchone()
        return dict(row) if row else None

    def fetch_reserva(reserva_id):
        row = get_db().execute(
            """
            SELECT r.id, r.equipamento_id, e.nome AS equipamento_nome, r.usuario,
                   r.inicio, r.fim, r.status, r.criado_em, r.cancelado_em
            FROM reservas r
            JOIN equipamentos e ON e.id = r.equipamento_id
            WHERE r.id = ?
            """,
            (reserva_id,),
        ).fetchone()
        return dict(row) if row else None

    def has_overlapping_reservation(equipamento_id, inicio, fim):
        row = get_db().execute(
            """
            SELECT 1
            FROM reservas
            WHERE equipamento_id = ?
              AND status = 'ativa'
              AND inicio < ?
              AND fim > ?
            LIMIT 1
            """,
            (equipamento_id, serialize_datetime(fim), serialize_datetime(inicio)),
        ).fetchone()
        return row is not None

    return app


def get_json_payload():
    if not request.is_json:
        return None
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def normalize_text(value):
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None


def parse_datetime(value, field_name):
    if not isinstance(value, str) or not value.strip():
        return None, f"Campo '{field_name}' e obrigatorio. {DATETIME_FORMAT_HINT}"
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None, f"Campo '{field_name}' deve estar em ISO 8601. {DATETIME_FORMAT_HINT}"
    return parsed, None


def serialize_datetime(value):
    return value.isoformat()


def error_response(message, status_code):
    return jsonify({"erro": message}), status_code


app = create_app()
