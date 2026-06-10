import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, g, jsonify, request


app = Flask(__name__)

DATABASE_PATH = os.environ.get("LABRESERVA_DB_PATH", str(Path(__file__).with_name("labreserva.sqlite3")))


def get_db():
    if "db" not in g:
        db_dir = os.path.dirname(DATABASE_PATH)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

        connection = sqlite3.connect(DATABASE_PATH)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection

    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            descricao TEXT,
            localizacao TEXT,
            criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipamento_id INTEGER NOT NULL,
            responsavel TEXT NOT NULL,
            inicio TEXT NOT NULL,
            fim TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ativa',
            criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            cancelado_em TEXT,
            FOREIGN KEY (equipamento_id) REFERENCES equipamentos (id)
        );

        CREATE INDEX IF NOT EXISTS idx_reservas_equipamento_status
            ON reservas (equipamento_id, status);
        """
    )
    db.commit()


@app.before_request
def prepare_database():
    init_db()


def row_to_dict(row):
    return dict(row)


def json_error(message, status_code, details=None):
    payload = {"erro": message}
    if details:
        payload["detalhes"] = details
    return jsonify(payload), status_code


def get_json_payload():
    if not request.is_json:
        return None, json_error("Requisicao deve usar JSON.", 415)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, json_error("JSON invalido.", 400)

    return payload, None


def clean_text(value):
    if not isinstance(value, str):
        return None

    value = value.strip()
    return value or None


def parse_datetime(value, field_name, errors):
    if not isinstance(value, str) or not value.strip():
        errors[field_name] = "Campo obrigatorio em formato ISO 8601."
        return None

    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"

    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        errors[field_name] = "Use um datetime ISO 8601 valido."
        return None

    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)

    return parsed


def datetime_to_storage(value):
    return value.isoformat(timespec="seconds")


def equipamento_exists(equipamento_id):
    row = get_db().execute(
        "SELECT id FROM equipamentos WHERE id = ?",
        (equipamento_id,),
    ).fetchone()
    return row is not None


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/equipamentos")
def criar_equipamento():
    payload, error = get_json_payload()
    if error:
        return error

    nome = clean_text(payload.get("nome"))
    descricao = clean_text(payload.get("descricao")) if "descricao" in payload else None
    localizacao = clean_text(payload.get("localizacao", payload.get("local"))) if (
        "localizacao" in payload or "local" in payload
    ) else None

    errors = {}
    if nome is None:
        errors["nome"] = "Campo obrigatorio."

    if "descricao" in payload and payload.get("descricao") is not None and descricao is None:
        errors["descricao"] = "Deve ser texto nao vazio quando informado."

    if ("localizacao" in payload or "local" in payload) and localizacao is None:
        errors["localizacao"] = "Deve ser texto nao vazio quando informado."

    if errors:
        return json_error("Entrada invalida.", 400, errors)

    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO equipamentos (nome, descricao, localizacao)
        VALUES (?, ?, ?)
        """,
        (nome, descricao, localizacao),
    )
    db.commit()

    equipamento = db.execute(
        "SELECT id, nome, descricao, localizacao, criado_em FROM equipamentos WHERE id = ?",
        (cursor.lastrowid,),
    ).fetchone()

    return jsonify(row_to_dict(equipamento)), 201


@app.get("/equipamentos")
def listar_equipamentos():
    equipamentos = get_db().execute(
        """
        SELECT id, nome, descricao, localizacao, criado_em
        FROM equipamentos
        ORDER BY id
        """
    ).fetchall()
    return jsonify([row_to_dict(row) for row in equipamentos])


@app.post("/reservas")
def criar_reserva():
    payload, error = get_json_payload()
    if error:
        return error

    errors = {}
    equipamento_id = payload.get("equipamento_id")
    responsavel = clean_text(payload.get("responsavel", payload.get("usuario")))
    inicio = parse_datetime(payload.get("inicio"), "inicio", errors)
    fim = parse_datetime(payload.get("fim"), "fim", errors)

    if not isinstance(equipamento_id, int) or isinstance(equipamento_id, bool):
        errors["equipamento_id"] = "Campo obrigatorio inteiro."
    elif not equipamento_exists(equipamento_id):
        errors["equipamento_id"] = "Equipamento nao encontrado."

    if responsavel is None:
        errors["responsavel"] = "Campo obrigatorio."

    if inicio and fim and fim <= inicio:
        errors["fim"] = "Deve ser posterior ao inicio."

    if errors:
        return json_error("Entrada invalida.", 400, errors)

    inicio_storage = datetime_to_storage(inicio)
    fim_storage = datetime_to_storage(fim)
    db = get_db()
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
        (equipamento_id, fim_storage, inicio_storage),
    ).fetchone()

    if conflito:
        return json_error("Reserva sobreposta para o equipamento.", 409)

    cursor = db.execute(
        """
        INSERT INTO reservas (equipamento_id, responsavel, inicio, fim)
        VALUES (?, ?, ?, ?)
        """,
        (equipamento_id, responsavel, inicio_storage, fim_storage),
    )
    db.commit()

    reserva = db.execute(
        """
        SELECT id, equipamento_id, responsavel, inicio, fim, status, criado_em, cancelado_em
        FROM reservas
        WHERE id = ?
        """,
        (cursor.lastrowid,),
    ).fetchone()

    return jsonify(row_to_dict(reserva)), 201


@app.get("/reservas")
def listar_reservas():
    status = request.args.get("status")
    equipamento_id = request.args.get("equipamento_id")
    clauses = []
    values = []

    if status:
        status = status.strip().lower()
        if status not in {"ativa", "cancelada"}:
            return json_error("Status invalido.", 400, {"status": "Use 'ativa' ou 'cancelada'."})
        clauses.append("r.status = ?")
        values.append(status)

    if equipamento_id:
        try:
            equipamento_id_value = int(equipamento_id)
        except ValueError:
            return json_error("Entrada invalida.", 400, {"equipamento_id": "Use um inteiro."})
        clauses.append("r.equipamento_id = ?")
        values.append(equipamento_id_value)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    reservas = get_db().execute(
        f"""
        SELECT
            r.id,
            r.equipamento_id,
            e.nome AS equipamento_nome,
            r.responsavel,
            r.inicio,
            r.fim,
            r.status,
            r.criado_em,
            r.cancelado_em
        FROM reservas r
        JOIN equipamentos e ON e.id = r.equipamento_id
        {where_sql}
        ORDER BY r.inicio, r.id
        """,
        values,
    ).fetchall()

    return jsonify([row_to_dict(row) for row in reservas])


@app.delete("/reservas/<int:reserva_id>")
@app.post("/reservas/<int:reserva_id>/cancelar")
def cancelar_reserva(reserva_id):
    db = get_db()
    reserva = db.execute(
        """
        SELECT id, equipamento_id, responsavel, inicio, fim, status, criado_em, cancelado_em
        FROM reservas
        WHERE id = ?
        """,
        (reserva_id,),
    ).fetchone()

    if reserva is None:
        return json_error("Reserva nao encontrada.", 404)

    if reserva["status"] == "cancelada":
        return jsonify(row_to_dict(reserva))

    db.execute(
        """
        UPDATE reservas
        SET status = 'cancelada', cancelado_em = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (reserva_id,),
    )
    db.commit()

    reserva_cancelada = db.execute(
        """
        SELECT id, equipamento_id, responsavel, inicio, fim, status, criado_em, cancelado_em
        FROM reservas
        WHERE id = ?
        """,
        (reserva_id,),
    ).fetchone()

    return jsonify(row_to_dict(reserva_cancelada))


@app.errorhandler(404)
def not_found(_error):
    return json_error("Recurso nao encontrado.", 404)


@app.errorhandler(405)
def method_not_allowed(_error):
    return json_error("Metodo nao permitido.", 405)
