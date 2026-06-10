import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from flask import Flask, g, jsonify, request


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["DATABASE"] = os.environ.get(
        "LABRESERVA_DB_PATH",
        str(Path(__file__).with_name("labreserva.sqlite3")),
    )

    @app.teardown_appcontext
    def close_db(_error: BaseException | None = None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/equipamentos")
    def criar_equipamento():
        data, error = get_json_body()
        if error:
            return error

        nome = clean_text(data.get("nome"))
        descricao = clean_text(data.get("descricao"))

        if not nome:
            return json_error("Campo 'nome' e obrigatorio.", 400)

        db = get_db()
        cursor = db.execute(
            "INSERT INTO equipamentos (nome, descricao) VALUES (?, ?)",
            (nome, descricao),
        )
        db.commit()

        equipamento = fetch_one(
            "SELECT id, nome, descricao, criado_em FROM equipamentos WHERE id = ?",
            (cursor.lastrowid,),
        )
        return jsonify({"equipamento": dict(equipamento)}), 201

    @app.get("/equipamentos")
    def listar_equipamentos():
        rows = fetch_all(
            """
            SELECT id, nome, descricao, criado_em
            FROM equipamentos
            ORDER BY id
            """
        )
        return jsonify({"equipamentos": [dict(row) for row in rows]})

    @app.post("/reservas")
    def criar_reserva():
        data, error = get_json_body()
        if error:
            return error

        equipamento_id = data.get("equipamento_id")
        responsavel = clean_text(data.get("responsavel"))
        inicio_raw = data.get("inicio")
        fim_raw = data.get("fim")

        if not isinstance(equipamento_id, int) or isinstance(equipamento_id, bool):
            return json_error("Campo 'equipamento_id' deve ser um inteiro.", 400)
        if not responsavel:
            return json_error("Campo 'responsavel' e obrigatorio.", 400)

        inicio = parse_datetime(inicio_raw, "inicio")
        if not isinstance(inicio, datetime):
            return inicio
        fim = parse_datetime(fim_raw, "fim")
        if not isinstance(fim, datetime):
            return fim
        if inicio >= fim:
            return json_error("Campo 'fim' deve ser posterior ao campo 'inicio'.", 400)

        if fetch_one("SELECT id FROM equipamentos WHERE id = ?", (equipamento_id,)) is None:
            return json_error("Equipamento nao encontrado.", 404)

        inicio_iso = inicio.isoformat()
        fim_iso = fim.isoformat()
        if existe_sobreposicao(equipamento_id, inicio_iso, fim_iso):
            return json_error("Ja existe reserva ativa sobreposta para este equipamento.", 409)

        cursor = get_db().execute(
            """
            INSERT INTO reservas (equipamento_id, responsavel, inicio, fim, status)
            VALUES (?, ?, ?, ?, 'ativa')
            """,
            (equipamento_id, responsavel, inicio_iso, fim_iso),
        )
        get_db().commit()

        reserva = buscar_reserva(cursor.lastrowid)
        return jsonify({"reserva": dict(reserva)}), 201

    @app.get("/reservas")
    def listar_reservas():
        equipamento_id = request.args.get("equipamento_id")
        status = request.args.get("status")
        filtros = []
        params: list[object] = []

        if equipamento_id is not None:
            try:
                equipamento_int = int(equipamento_id)
            except ValueError:
                return json_error("Parametro 'equipamento_id' deve ser um inteiro.", 400)
            filtros.append("r.equipamento_id = ?")
            params.append(equipamento_int)

        if status is not None:
            if status not in {"ativa", "cancelada"}:
                return json_error("Parametro 'status' deve ser 'ativa' ou 'cancelada'.", 400)
            filtros.append("r.status = ?")
            params.append(status)

        where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
        rows = fetch_all(
            f"""
            SELECT r.id, r.equipamento_id, e.nome AS equipamento_nome, r.responsavel,
                   r.inicio, r.fim, r.status, r.criado_em, r.cancelado_em
            FROM reservas r
            JOIN equipamentos e ON e.id = r.equipamento_id
            {where}
            ORDER BY r.inicio, r.id
            """,
            tuple(params),
        )
        return jsonify({"reservas": [dict(row) for row in rows]})

    @app.post("/reservas/<int:reserva_id>/cancelar")
    def cancelar_reserva_post(reserva_id: int):
        return cancelar_reserva(reserva_id)

    @app.delete("/reservas/<int:reserva_id>")
    def cancelar_reserva_delete(reserva_id: int):
        return cancelar_reserva(reserva_id)

    def cancelar_reserva(reserva_id: int):
        reserva = fetch_one("SELECT id, status FROM reservas WHERE id = ?", (reserva_id,))
        if reserva is None:
            return json_error("Reserva nao encontrada.", 404)
        if reserva["status"] == "cancelada":
            return json_error("Reserva ja esta cancelada.", 409)

        get_db().execute(
            """
            UPDATE reservas
            SET status = 'cancelada', cancelado_em = ?
            WHERE id = ?
            """,
            (now_iso(), reserva_id),
        )
        get_db().commit()

        return jsonify({"reserva": dict(buscar_reserva(reserva_id))})

    with app.app_context():
        init_db()

    return app


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        db_path = Path(current_app_database())
        db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        g.db = connection
    return g.db


def current_app_database() -> str:
    from flask import current_app

    return current_app.config["DATABASE"]


def init_db() -> None:
    get_db().executescript(
        """
        CREATE TABLE IF NOT EXISTS equipamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            descricao TEXT,
            criado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
        );

        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipamento_id INTEGER NOT NULL,
            responsavel TEXT NOT NULL,
            inicio TEXT NOT NULL,
            fim TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('ativa', 'cancelada')),
            criado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
            cancelado_em TEXT,
            FOREIGN KEY (equipamento_id) REFERENCES equipamentos (id)
        );

        CREATE INDEX IF NOT EXISTS idx_reservas_equipamento_status
            ON reservas (equipamento_id, status);
        """
    )
    get_db().commit()


def get_json_body():
    if not request.is_json:
        return None, json_error("Requisicao deve usar JSON.", 415)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, json_error("Corpo JSON deve ser um objeto.", 400)
    return data, None


def clean_text(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        return ""
    value = value.strip()
    return value or None


def parse_datetime(value: object, field_name: str):
    if not isinstance(value, str) or not value.strip():
        return json_error(f"Campo '{field_name}' deve ser uma data/hora ISO 8601.", 400)

    normalized = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return json_error(f"Campo '{field_name}' deve ser uma data/hora ISO 8601 valida.", 400)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def existe_sobreposicao(equipamento_id: int, inicio: str, fim: str) -> bool:
    row = fetch_one(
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
    )
    return row is not None


def buscar_reserva(reserva_id: int) -> sqlite3.Row:
    return fetch_one(
        """
        SELECT r.id, r.equipamento_id, e.nome AS equipamento_nome, r.responsavel,
               r.inicio, r.fim, r.status, r.criado_em, r.cancelado_em
        FROM reservas r
        JOIN equipamentos e ON e.id = r.equipamento_id
        WHERE r.id = ?
        """,
        (reserva_id,),
    )


def fetch_one(query: str, params: tuple[object, ...] = ()) -> sqlite3.Row | None:
    return get_db().execute(query, params).fetchone()


def fetch_all(query: str, params: tuple[object, ...] = ()) -> list[sqlite3.Row]:
    return get_db().execute(query, params).fetchall()


def json_error(message: str, status_code: int):
    response = jsonify({"erro": message})
    response.status_code = status_code
    return response


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


app = create_app()
