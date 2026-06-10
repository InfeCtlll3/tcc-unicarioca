import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, current_app, g, jsonify, request


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "labreserva.sqlite3"


def create_app() -> Flask:
    flask_app = Flask(__name__)
    flask_app.config["DATABASE"] = os.environ.get(
        "LABRESERVA_DB_PATH", str(DEFAULT_DB_PATH)
    )

    register_routes(flask_app)
    register_error_handlers(flask_app)
    flask_app.teardown_appcontext(close_db)

    with flask_app.app_context():
        init_db()

    return flask_app


class ApiError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(error=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db() -> None:
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE,
            descricao TEXT,
            localizacao TEXT,
            criado_em TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipamento_id INTEGER NOT NULL,
            solicitante TEXT NOT NULL,
            inicio TEXT NOT NULL,
            fim TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('ativa', 'cancelada')),
            criado_em TEXT NOT NULL,
            cancelado_em TEXT,
            FOREIGN KEY (equipamento_id) REFERENCES equipamentos (id)
        );

        CREATE INDEX IF NOT EXISTS idx_reservas_equipamento_status
            ON reservas (equipamento_id, status, inicio, fim);
        """
    )
    conn.commit()


def register_error_handlers(flask_app: Flask) -> None:
    @flask_app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        return jsonify({"erro": error.message}), error.status_code

    @flask_app.errorhandler(404)
    def handle_not_found(error):
        return jsonify({"erro": "recurso nao encontrado"}), 404

    @flask_app.errorhandler(405)
    def handle_method_not_allowed(error):
        return jsonify({"erro": "metodo nao permitido"}), 405


def register_routes(flask_app: Flask) -> None:
    @flask_app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @flask_app.post("/equipamentos")
    def criar_equipamento():
        data = require_json_object()
        nome = require_non_empty_string(data, "nome")
        descricao = optional_string(data, "descricao")
        localizacao = optional_string(data, "localizacao")
        now = utc_now()

        conn = get_db()
        try:
            cursor = conn.execute(
                """
                INSERT INTO equipamentos (nome, descricao, localizacao, criado_em)
                VALUES (?, ?, ?, ?)
                """,
                (nome, descricao, localizacao, now),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc):
                raise ApiError("equipamento com este nome ja existe", 409) from exc
            raise

        equipamento = conn.execute(
            "SELECT * FROM equipamentos WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        response = jsonify(equipamento_to_dict(equipamento))
        response.status_code = 201
        response.headers["Location"] = f"/equipamentos/{equipamento['id']}"
        return response

    @flask_app.get("/equipamentos")
    def listar_equipamentos():
        rows = get_db().execute(
            "SELECT * FROM equipamentos ORDER BY id ASC"
        ).fetchall()
        return jsonify([equipamento_to_dict(row) for row in rows])

    @flask_app.post("/reservas")
    def criar_reserva():
        data = require_json_object()
        equipamento_id = require_positive_int(data, "equipamento_id")
        solicitante = require_reservation_requester(data)
        inicio = parse_iso_datetime_field(data, "inicio")
        fim = parse_iso_datetime_field(data, "fim")

        if inicio >= fim:
            raise ApiError("inicio deve ser anterior ao fim")

        conn = get_db()
        equipamento = conn.execute(
            "SELECT id FROM equipamentos WHERE id = ?", (equipamento_id,)
        ).fetchone()
        if equipamento is None:
            raise ApiError("equipamento nao encontrado", 404)

        overlapping = conn.execute(
            """
            SELECT id FROM reservas
            WHERE equipamento_id = ?
              AND status = 'ativa'
              AND inicio < ?
              AND fim > ?
            LIMIT 1
            """,
            (equipamento_id, to_storage_datetime(fim), to_storage_datetime(inicio)),
        ).fetchone()
        if overlapping is not None:
            raise ApiError("ja existe reserva ativa sobreposta para este equipamento", 409)

        cursor = conn.execute(
            """
            INSERT INTO reservas
                (equipamento_id, solicitante, inicio, fim, status, criado_em)
            VALUES (?, ?, ?, ?, 'ativa', ?)
            """,
            (
                equipamento_id,
                solicitante,
                to_storage_datetime(inicio),
                to_storage_datetime(fim),
                utc_now(),
            ),
        )
        conn.commit()

        reserva = fetch_reserva(cursor.lastrowid)
        response = jsonify(reserva_to_dict(reserva))
        response.status_code = 201
        response.headers["Location"] = f"/reservas/{reserva['id']}"
        return response

    @flask_app.get("/reservas")
    def listar_reservas():
        status = request.args.get("status")
        equipamento_id = request.args.get("equipamento_id")
        status_filter = None
        equipamento_id_filter = None

        if status is not None:
            if status not in {"ativa", "cancelada"}:
                raise ApiError("status deve ser 'ativa' ou 'cancelada'")
            status_filter = status

        if equipamento_id is not None:
            try:
                equipamento_id_int = int(equipamento_id)
            except ValueError as exc:
                raise ApiError("equipamento_id deve ser inteiro positivo") from exc
            if equipamento_id_int <= 0:
                raise ApiError("equipamento_id deve ser inteiro positivo")
            equipamento_id_filter = equipamento_id_int

        query = """
            SELECT r.*, e.nome AS equipamento_nome
            FROM reservas r
            JOIN equipamentos e ON e.id = r.equipamento_id
            ORDER BY r.inicio ASC, r.id ASC
            """
        params = []
        if status_filter is not None and equipamento_id_filter is not None:
            query = """
            SELECT r.*, e.nome AS equipamento_nome
            FROM reservas r
            JOIN equipamentos e ON e.id = r.equipamento_id
            WHERE r.status = ? AND r.equipamento_id = ?
            ORDER BY r.inicio ASC, r.id ASC
            """
            params = [status_filter, equipamento_id_filter]
        elif status_filter is not None:
            query = """
            SELECT r.*, e.nome AS equipamento_nome
            FROM reservas r
            JOIN equipamentos e ON e.id = r.equipamento_id
            WHERE r.status = ?
            ORDER BY r.inicio ASC, r.id ASC
            """
            params = [status_filter]
        elif equipamento_id_filter is not None:
            query = """
            SELECT r.*, e.nome AS equipamento_nome
            FROM reservas r
            JOIN equipamentos e ON e.id = r.equipamento_id
            WHERE r.equipamento_id = ?
            ORDER BY r.inicio ASC, r.id ASC
            """
            params = [equipamento_id_filter]

        rows = get_db().execute(
            query,
            params,
        ).fetchall()
        return jsonify([reserva_to_dict(row) for row in rows])

    @flask_app.get("/reservas/<int:reserva_id>")
    def obter_reserva(reserva_id: int):
        reserva = fetch_reserva(reserva_id)
        if reserva is None:
            raise ApiError("reserva nao encontrada", 404)
        return jsonify(reserva_to_dict(reserva))

    @flask_app.patch("/reservas/<int:reserva_id>/cancelar")
    @flask_app.post("/reservas/<int:reserva_id>/cancelar")
    @flask_app.delete("/reservas/<int:reserva_id>")
    def cancelar_reserva(reserva_id: int):
        reserva = fetch_reserva(reserva_id)
        if reserva is None:
            raise ApiError("reserva nao encontrada", 404)
        if reserva["status"] == "cancelada":
            raise ApiError("reserva ja cancelada", 409)

        conn = get_db()
        conn.execute(
            """
            UPDATE reservas
            SET status = 'cancelada', cancelado_em = ?
            WHERE id = ?
            """,
            (utc_now(), reserva_id),
        )
        conn.commit()
        reserva_atualizada = fetch_reserva(reserva_id)
        if reserva_atualizada is None:
            raise ApiError("reserva nao encontrada", 404)
        return jsonify(reserva_to_dict(reserva_atualizada))


def require_json_object() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("corpo da requisicao deve ser um objeto JSON")
    return data


def require_non_empty_string(data: dict, field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ApiError(f"{field} deve ser uma string nao vazia")
    return value.strip()


def require_reservation_requester(data: dict) -> str:
    if "solicitante" in data:
        return require_non_empty_string(data, "solicitante")
    return require_non_empty_string(data, "responsavel")


def optional_string(data: dict, field: str) -> str | None:
    value = data.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError(f"{field} deve ser uma string")
    value = value.strip()
    return value or None


def require_positive_int(data: dict, field: str) -> int:
    value = data.get(field)
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ApiError(f"{field} deve ser inteiro positivo")
    return value


def parse_iso_datetime_field(data: dict, field: str) -> datetime:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ApiError(f"{field} deve ser data/hora ISO 8601")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApiError(f"{field} deve ser data/hora ISO 8601") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def to_storage_datetime(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def utc_now() -> str:
    return to_storage_datetime(datetime.now(timezone.utc))


def fetch_reserva(reserva_id: int) -> sqlite3.Row | None:
    return get_db().execute(
        """
        SELECT r.*, e.nome AS equipamento_nome
        FROM reservas r
        JOIN equipamentos e ON e.id = r.equipamento_id
        WHERE r.id = ?
        """,
        (reserva_id,),
    ).fetchone()


def equipamento_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "nome": row["nome"],
        "descricao": row["descricao"],
        "localizacao": row["localizacao"],
        "criado_em": row["criado_em"],
    }


def reserva_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "equipamento_id": row["equipamento_id"],
        "equipamento_nome": row["equipamento_nome"],
        "solicitante": row["solicitante"],
        "inicio": row["inicio"],
        "fim": row["fim"],
        "status": row["status"],
        "criado_em": row["criado_em"],
        "cancelado_em": row["cancelado_em"],
    }


app = create_app()
