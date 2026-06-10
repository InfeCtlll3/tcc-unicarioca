import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, g, jsonify, request


DEFAULT_DB_PATH = Path(__file__).with_name("labreserva.sqlite3")


app = Flask(__name__)


def get_db_path() -> str:
    return os.environ.get("LABRESERVA_DB_PATH", str(DEFAULT_DB_PATH))


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        db_path = get_db_path()
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


@app.teardown_appcontext
def close_db(error: Exception | None = None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE,
            descricao TEXT NOT NULL DEFAULT '',
            criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipamento_id INTEGER NOT NULL,
            solicitante TEXT NOT NULL,
            inicio TEXT NOT NULL,
            fim TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ativa',
            criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            cancelado_em TEXT,
            FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
        );

        CREATE INDEX IF NOT EXISTS idx_reservas_equipamento_periodo
            ON reservas (equipamento_id, inicio, fim, status);
        """
    )
    db.commit()


@app.before_request
def ensure_schema() -> None:
    init_db()


def error_response(message: str, status_code: int):
    response = jsonify({"erro": message})
    response.status_code = status_code
    return response


def request_json() -> dict | None:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    return data


def clean_string(value) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def parse_datetime(value, field_name: str) -> tuple[str | None, str | None]:
    if not isinstance(value, str) or not value.strip():
        return None, f"Campo '{field_name}' deve ser uma data/hora ISO 8601."

    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"

    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None, f"Campo '{field_name}' deve ser uma data/hora ISO 8601."

    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)

    return parsed.isoformat(timespec="seconds"), None


def row_to_equipamento(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "nome": row["nome"],
        "descricao": row["descricao"],
        "criado_em": row["criado_em"],
    }


def row_to_reserva(row: sqlite3.Row) -> dict:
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


def reserva_query() -> str:
    return """
        SELECT
            reservas.id,
            reservas.equipamento_id,
            equipamentos.nome AS equipamento_nome,
            reservas.solicitante,
            reservas.inicio,
            reservas.fim,
            reservas.status,
            reservas.criado_em,
            reservas.cancelado_em
        FROM reservas
        JOIN equipamentos ON equipamentos.id = reservas.equipamento_id
    """


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/equipamentos")
def listar_equipamentos():
    rows = get_db().execute(
        "SELECT id, nome, descricao, criado_em FROM equipamentos ORDER BY id"
    ).fetchall()
    return jsonify({"equipamentos": [row_to_equipamento(row) for row in rows]})


@app.post("/equipamentos")
def criar_equipamento():
    data = request_json()
    if data is None:
        return error_response("Corpo da requisição deve ser um objeto JSON.", 400)

    nome = clean_string(data.get("nome"))
    descricao = clean_string(data.get("descricao", ""))

    if not nome:
        return error_response("Campo 'nome' é obrigatório.", 400)

    try:
        cursor = get_db().execute(
            "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
            (nome, descricao),
        )
        get_db().commit()
    except sqlite3.IntegrityError:
        return error_response("Já existe equipamento com este nome.", 409)

    row = get_db().execute(
        "SELECT id, nome, descricao, criado_em FROM equipamentos WHERE id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    return jsonify(row_to_equipamento(row)), 201


@app.get("/reservas")
def listar_reservas():
    status = request.args.get("status")
    params: list[str] = []
    query = reserva_query()

    if status:
        status = status.strip().lower()
        if status not in {"ativa", "cancelada"}:
            return error_response("Filtro 'status' deve ser 'ativa' ou 'cancelada'.", 400)
        query += " WHERE reservas.status = ?"
        params.append(status)

    query += " ORDER BY reservas.inicio, reservas.id"
    rows = get_db().execute(query, params).fetchall()
    return jsonify({"reservas": [row_to_reserva(row) for row in rows]})


@app.post("/reservas")
def criar_reserva():
    data = request_json()
    if data is None:
        return error_response("Corpo da requisição deve ser um objeto JSON.", 400)

    equipamento_id = data.get("equipamento_id")
    if not isinstance(equipamento_id, int) or isinstance(equipamento_id, bool):
        return error_response("Campo 'equipamento_id' deve ser um inteiro.", 400)

    solicitante = clean_string(
        data.get("solicitante", data.get("responsavel", data.get("usuario")))
    )
    if not solicitante:
        return error_response("Campo 'solicitante' é obrigatório.", 400)

    inicio, erro_inicio = parse_datetime(data.get("inicio"), "inicio")
    if erro_inicio:
        return error_response(erro_inicio, 400)

    fim, erro_fim = parse_datetime(data.get("fim"), "fim")
    if erro_fim:
        return error_response(erro_fim, 400)

    if datetime.fromisoformat(inicio) >= datetime.fromisoformat(fim):
        return error_response("Campo 'fim' deve ser posterior a 'inicio'.", 400)

    db = get_db()
    equipamento = db.execute(
        "SELECT id FROM equipamentos WHERE id = ?",
        (equipamento_id,),
    ).fetchone()
    if equipamento is None:
        return error_response("Equipamento não encontrado.", 404)

    conflito = db.execute(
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
    if conflito is not None:
        return error_response("Já existe reserva ativa sobreposta para este equipamento.", 409)

    cursor = db.execute(
        """
        INSERT INTO reservas (equipamento_id, solicitante, inicio, fim)
        VALUES (?, ?, ?, ?)
        """,
        (equipamento_id, solicitante, inicio, fim),
    )
    db.commit()

    row = db.execute(f"{reserva_query()} WHERE reservas.id = ?", (cursor.lastrowid,)).fetchone()
    return jsonify(row_to_reserva(row)), 201


@app.get("/reservas/<int:reserva_id>")
def obter_reserva(reserva_id: int):
    row = get_db().execute(
        f"{reserva_query()} WHERE reservas.id = ?",
        (reserva_id,),
    ).fetchone()
    if row is None:
        return error_response("Reserva não encontrada.", 404)
    return jsonify(row_to_reserva(row))


def cancelar_reserva_por_id(reserva_id: int):
    db = get_db()
    row = db.execute(
        f"{reserva_query()} WHERE reservas.id = ?",
        (reserva_id,),
    ).fetchone()
    if row is None:
        return error_response("Reserva não encontrada.", 404)
    if row["status"] == "cancelada":
        return error_response("Reserva já está cancelada.", 409)

    db.execute(
        """
        UPDATE reservas
        SET status = 'cancelada', cancelado_em = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (reserva_id,),
    )
    db.commit()

    updated = db.execute(
        f"{reserva_query()} WHERE reservas.id = ?",
        (reserva_id,),
    ).fetchone()
    return jsonify(row_to_reserva(updated))


@app.patch("/reservas/<int:reserva_id>/cancelar")
def cancelar_reserva(reserva_id: int):
    return cancelar_reserva_por_id(reserva_id)


@app.post("/reservas/<int:reserva_id>/cancelar")
def cancelar_reserva_via_post(reserva_id: int):
    return cancelar_reserva_por_id(reserva_id)


@app.delete("/reservas/<int:reserva_id>")
def deletar_cancelando_reserva(reserva_id: int):
    return cancelar_reserva_por_id(reserva_id)


if __name__ == "__main__":
    app.run()
