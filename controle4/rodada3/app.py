import os
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, current_app, jsonify, request


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "labreserva.sqlite3"
DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%S"


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["DATABASE"] = os.environ.get("LABRESERVA_DB_PATH", str(DEFAULT_DB_PATH))

    init_db(app.config["DATABASE"])

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    @app.post("/equipamentos")
    def criar_equipamento():
        data = read_json()
        nome = normalize_text(data.get("nome"))
        descricao = normalize_text(data.get("descricao"))

        errors = {}
        if not nome:
            errors["nome"] = "Campo obrigatorio."

        if errors:
            return validation_error(errors)

        try:
            with get_connection() as conn:
                cursor = conn.execute(
                    "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
                    (nome, descricao),
                )
                equipamento = conn.execute(
                    "SELECT id, nome, descricao, criado_em FROM equipamentos WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
        except sqlite3.IntegrityError:
            return jsonify({"erro": "Ja existe equipamento com este nome."}), 409

        return jsonify(row_to_dict(equipamento)), 201

    @app.get("/equipamentos")
    def listar_equipamentos():
        with get_connection() as conn:
            equipamentos = conn.execute(
                "SELECT id, nome, descricao, criado_em FROM equipamentos ORDER BY id"
            ).fetchall()

        return jsonify([row_to_dict(row) for row in equipamentos]), 200

    @app.post("/reservas")
    def criar_reserva():
        data = read_json()
        equipamento_id = data.get("equipamento_id")
        solicitante = first_text_value(data, "solicitante", "responsavel", "usuario")
        inicio_raw = normalize_text(data.get("inicio"))
        fim_raw = normalize_text(data.get("fim"))

        errors = {}
        equipamento_id = parse_positive_int(equipamento_id, "equipamento_id", errors)
        if not solicitante:
            errors["solicitante"] = "Campo obrigatorio."

        inicio = parse_datetime(inicio_raw, "inicio", errors)
        fim = parse_datetime(fim_raw, "fim", errors)
        if inicio and fim and inicio >= fim:
            errors["fim"] = "Deve ser posterior ao inicio."

        with get_connection() as conn:
            if equipamento_id is not None:
                equipamento = conn.execute(
                    "SELECT id FROM equipamentos WHERE id = ?",
                    (equipamento_id,),
                ).fetchone()
                if equipamento is None:
                    return jsonify({"erro": "Equipamento nao encontrado."}), 404

            if errors:
                return validation_error(errors)

            sobreposicao = conn.execute(
                """
                SELECT id
                  FROM reservas
                 WHERE equipamento_id = ?
                   AND status = 'ativa'
                   AND inicio < ?
                   AND fim > ?
                 LIMIT 1
                """,
                (equipamento_id, format_datetime(fim), format_datetime(inicio)),
            ).fetchone()
            if sobreposicao is not None:
                return jsonify({"erro": "Reserva ativa sobreposta para este equipamento."}), 409

            cursor = conn.execute(
                """
                INSERT INTO reservas (equipamento_id, solicitante, inicio, fim, status)
                VALUES (?, ?, ?, ?, 'ativa')
                """,
                (equipamento_id, solicitante, format_datetime(inicio), format_datetime(fim)),
            )
            reserva = fetch_reserva(conn, cursor.lastrowid)

        return jsonify(row_to_dict(reserva)), 201

    @app.get("/reservas")
    def listar_reservas():
        equipamento_id = request.args.get("equipamento_id")
        status = request.args.get("status")
        errors = {}
        query = """
            SELECT r.id,
                   r.equipamento_id,
                   e.nome AS equipamento_nome,
                   r.solicitante,
                   r.inicio,
                   r.fim,
                   r.status,
                   r.criado_em,
                   r.cancelado_em
              FROM reservas r
              JOIN equipamentos e ON e.id = r.equipamento_id
        """
        params = []
        filters = []

        if equipamento_id is not None:
            parsed_id = parse_positive_int(equipamento_id, "equipamento_id", errors)
            if parsed_id is not None:
                filters.append("r.equipamento_id = ?")
                params.append(parsed_id)

        if status is not None:
            status = normalize_text(status)
            if status not in {"ativa", "cancelada"}:
                errors["status"] = "Use 'ativa' ou 'cancelada'."
            else:
                filters.append("r.status = ?")
                params.append(status)

        if errors:
            return validation_error(errors)

        if filters:
            query += " WHERE " + " AND ".join(filters)
        query += " ORDER BY r.inicio, r.id"

        with get_connection() as conn:
            reservas = conn.execute(query, params).fetchall()

        return jsonify([row_to_dict(row) for row in reservas]), 200

    @app.delete("/reservas/<int:reserva_id>")
    @app.patch("/reservas/<int:reserva_id>/cancelar")
    @app.post("/reservas/<int:reserva_id>/cancelar")
    def cancelar_reserva(reserva_id: int):
        with get_connection() as conn:
            reserva = conn.execute(
                "SELECT id, status FROM reservas WHERE id = ?",
                (reserva_id,),
            ).fetchone()
            if reserva is None:
                return jsonify({"erro": "Reserva nao encontrada."}), 404
            if reserva["status"] == "cancelada":
                return jsonify({"erro": "Reserva ja esta cancelada."}), 409

            conn.execute(
                """
                UPDATE reservas
                   SET status = 'cancelada',
                       cancelado_em = ?
                 WHERE id = ?
                """,
                (format_datetime(datetime.utcnow()), reserva_id),
            )
            reserva_cancelada = fetch_reserva(conn, reserva_id)

        return jsonify(row_to_dict(reserva_cancelada)), 200

    return app


def init_db(db_path: str) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS equipamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL UNIQUE,
                descricao TEXT,
                criado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now'))
            );

            CREATE TABLE IF NOT EXISTS reservas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                equipamento_id INTEGER NOT NULL,
                solicitante TEXT NOT NULL,
                inicio TEXT NOT NULL,
                fim TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ativa' CHECK (status IN ('ativa', 'cancelada')),
                criado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now')),
                cancelado_em TEXT,
                FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
            );

            CREATE INDEX IF NOT EXISTS idx_reservas_equipamento_periodo
                ON reservas (equipamento_id, status, inicio, fim);
            """
        )


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(current_app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def read_json() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def normalize_text(value):
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None


def first_text_value(data: dict, *fields: str):
    for field in fields:
        value = normalize_text(data.get(field))
        if value:
            return value
    return None


def parse_positive_int(value, field: str, errors: dict):
    if value is None or value == "":
        errors[field] = "Campo obrigatorio."
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        errors[field] = "Deve ser um inteiro positivo."
        return None
    if parsed <= 0:
        errors[field] = "Deve ser um inteiro positivo."
        return None
    return parsed


def parse_datetime(value, field: str, errors: dict):
    if not value:
        errors[field] = "Campo obrigatorio."
        return None
    try:
        return datetime.strptime(value, DATETIME_FORMAT)
    except ValueError:
        errors[field] = "Use o formato YYYY-MM-DDTHH:MM:SS."
        return None


def format_datetime(value: datetime) -> str:
    return value.strftime(DATETIME_FORMAT)


def validation_error(errors: dict):
    return jsonify({"erro": "Dados invalidos.", "campos": errors}), 400


def row_to_dict(row: sqlite3.Row) -> dict:
    return {key: row[key] for key in row.keys()}


def fetch_reserva(conn: sqlite3.Connection, reserva_id: int) -> sqlite3.Row:
    return conn.execute(
        """
        SELECT r.id,
               r.equipamento_id,
               e.nome AS equipamento_nome,
               r.solicitante,
               r.inicio,
               r.fim,
               r.status,
               r.criado_em,
               r.cancelado_em
          FROM reservas r
          JOIN equipamentos e ON e.id = r.equipamento_id
         WHERE r.id = ?
        """,
        (reserva_id,),
    ).fetchone()


app = create_app()
