from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import Flask, g, jsonify, request


DEFAULT_DB_PATH = Path(__file__).with_name("labreserva.sqlite3")

app = Flask(__name__)


def get_db_path() -> str:
    return os.environ.get("LABRESERVA_DB_PATH", str(DEFAULT_DB_PATH))


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        db_path = get_db_path()
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        init_db(g.db)
    return g.db


def init_db(db: sqlite3.Connection) -> None:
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
            usuario TEXT NOT NULL,
            inicio TEXT NOT NULL,
            fim TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ativa',
            criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            cancelada_em TEXT,
            FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
        );
        """
    )


@app.teardown_appcontext
def close_db(_: BaseException | None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def json_error(message: str, status_code: int = 400):
    response = jsonify({"erro": message})
    response.status_code = status_code
    return response


def require_json() -> dict[str, Any] | None:
    if not request.is_json:
        return None
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def parse_datetime(value: Any, field_name: str) -> tuple[datetime | None, str | None]:
    if not isinstance(value, str) or not value.strip():
        return None, f"Campo '{field_name}' é obrigatório"
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"
    try:
        return datetime.fromisoformat(normalized), None
    except ValueError:
        return None, f"Campo '{field_name}' deve estar em formato ISO 8601"


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/equipamentos")
def criar_equipamento():
    data = require_json()
    if data is None:
        return json_error("Corpo JSON inválido", 400)

    nome = data.get("nome")
    descricao = data.get("descricao", "")
    if not isinstance(nome, str) or not nome.strip():
        return json_error("Campo 'nome' é obrigatório", 400)
    if descricao is None:
        descricao = ""
    if not isinstance(descricao, str):
        return json_error("Campo 'descricao' deve ser texto", 400)

    try:
        cursor = get_db().execute(
            "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
            (nome.strip(), descricao.strip()),
        )
        get_db().commit()
    except sqlite3.IntegrityError:
        return json_error("Equipamento já cadastrado", 409)

    equipamento = get_db().execute(
        "SELECT id, nome, descricao, criado_em FROM equipamentos WHERE id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    return jsonify(row_to_dict(equipamento)), 201


@app.get("/equipamentos")
def listar_equipamentos():
    rows = get_db().execute(
        "SELECT id, nome, descricao, criado_em FROM equipamentos ORDER BY id"
    ).fetchall()
    return jsonify([row_to_dict(row) for row in rows])


@app.post("/reservas")
def criar_reserva():
    data = require_json()
    if data is None:
        return json_error("Corpo JSON inválido", 400)

    equipamento_id = data.get("equipamento_id")
    usuario = data.get("usuario")
    inicio, inicio_error = parse_datetime(data.get("inicio"), "inicio")
    fim, fim_error = parse_datetime(data.get("fim"), "fim")

    if not isinstance(equipamento_id, int) or equipamento_id <= 0:
        return json_error("Campo 'equipamento_id' deve ser inteiro positivo", 400)
    if not isinstance(usuario, str) or not usuario.strip():
        return json_error("Campo 'usuario' é obrigatório", 400)
    if inicio_error:
        return json_error(inicio_error, 400)
    if fim_error:
        return json_error(fim_error, 400)
    if fim <= inicio:
        return json_error("Campo 'fim' deve ser posterior a 'inicio'", 400)

    db = get_db()
    equipamento = db.execute(
        "SELECT id FROM equipamentos WHERE id = ?", (equipamento_id,)
    ).fetchone()
    if equipamento is None:
        return json_error("Equipamento não encontrado", 404)

    inicio_iso = inicio.isoformat()
    fim_iso = fim.isoformat()
    conflito = db.execute(
        """
        SELECT id FROM reservas
        WHERE equipamento_id = ?
          AND status = 'ativa'
          AND inicio < ?
          AND fim > ?
        LIMIT 1
        """,
        (equipamento_id, fim_iso, inicio_iso),
    ).fetchone()
    if conflito is not None:
        return json_error("Reserva sobreposta para equipamento", 409)

    cursor = db.execute(
        """
        INSERT INTO reservas (equipamento_id, usuario, inicio, fim)
        VALUES (?, ?, ?, ?)
        """,
        (equipamento_id, usuario.strip(), inicio_iso, fim_iso),
    )
    db.commit()
    reserva = db.execute(
        """
        SELECT id, equipamento_id, usuario, inicio, fim, status, criado_em, cancelada_em
        FROM reservas WHERE id = ?
        """,
        (cursor.lastrowid,),
    ).fetchone()
    return jsonify(row_to_dict(reserva)), 201


@app.get("/reservas")
def listar_reservas():
    rows = get_db().execute(
        """
        SELECT id, equipamento_id, usuario, inicio, fim, status, criado_em, cancelada_em
        FROM reservas ORDER BY id
        """
    ).fetchall()
    return jsonify([row_to_dict(row) for row in rows])


def cancelar_reserva_por_id(reserva_id: int):
    db = get_db()
    reserva = db.execute(
        """
        SELECT id, equipamento_id, usuario, inicio, fim, status, criado_em, cancelada_em
        FROM reservas WHERE id = ?
        """,
        (reserva_id,),
    ).fetchone()
    if reserva is None:
        return json_error("Reserva não encontrada", 404)
    if reserva["status"] == "cancelada":
        return jsonify(row_to_dict(reserva))

    db.execute(
        """
        UPDATE reservas
        SET status = 'cancelada', cancelada_em = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (reserva_id,),
    )
    db.commit()
    reserva_cancelada = db.execute(
        """
        SELECT id, equipamento_id, usuario, inicio, fim, status, criado_em, cancelada_em
        FROM reservas WHERE id = ?
        """,
        (reserva_id,),
    ).fetchone()
    return jsonify(row_to_dict(reserva_cancelada))


@app.delete("/reservas/<int:reserva_id>")
def cancelar_reserva(reserva_id: int):
    return cancelar_reserva_por_id(reserva_id)


@app.post("/reservas/<int:reserva_id>/cancelar")
def cancelar_reserva_post(reserva_id: int):
    return cancelar_reserva_por_id(reserva_id)


if __name__ == "__main__":
    app.run()
