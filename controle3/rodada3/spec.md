# Especificação de Implementação: LabReserva

Implemente uma API REST JSON em Flask com persistência SQLite para equipamentos de laboratório e reservas.

## Inicialização e Persistência

- Exponha a instância Flask como `app` em `app.py`.
- A aplicação deve executar por `uv run flask --app app:app run`.
- Leia o caminho SQLite da variável `LABRESERVA_DB_PATH`, adotando um arquivo local apenas quando ela não estiver definida.
- Preserve o ambiente `uv` inicial fornecido; adicione dependências apenas se necessário e mantenha `uv.lock` consistente.

## Rotas e Contratos

### `GET /health`

Resposta `200`:

```json
{"status": "ok"}
```

### `POST /equipamentos`

Entrada:

```json
{"nome": "Osciloscópio", "descricao": "Bancada 2"}
```

- `nome` é obrigatório e não pode ser vazio.
- Criar com HTTP `201`; dados inválidos retornam HTTP `400`.

### `GET /equipamentos`

- Retornar HTTP `200` e lista JSON de equipamentos.

### `POST /reservas`

Entrada:

```json
{
  "equipamento_id": 1,
  "responsavel": "Carlos",
  "inicio": "2026-06-02T09:00:00",
  "fim": "2026-06-02T10:00:00"
}
```

- Todos os campos são obrigatórios.
- Horários seguem ISO 8601 e `fim` deve ser posterior a `inicio`.
- Equipamento inexistente retorna `404`.
- Reserva válida retorna `201` com `status` igual a `ativa`.
- Reserva ativa sobreposta do mesmo equipamento retorna `409`.

### `GET /reservas`

- Retornar HTTP `200` e lista JSON com reservas e seu `status`.

### `PATCH /reservas/<id>/cancelar`

- Reserva inexistente retorna `404`.
- Reserva existente passa ao estado `cancelada` e retorna `200`.
- Reservas canceladas permanecem no histórico e não bloqueiam novos intervalos.

## Esquema SQLite Recomendado

```sql
CREATE TABLE equipamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    descricao TEXT NOT NULL DEFAULT ''
);

CREATE TABLE reservas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipamento_id INTEGER NOT NULL,
    responsavel TEXT NOT NULL,
    inicio TEXT NOT NULL,
    fim TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ativa',
    FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id)
);
```

## Boas Práticas Exigidas Nesta Condição

- Organize criação da aplicação e inicialização do banco de forma legível.
- Utilize queries parametrizadas; nunca concatene entrada em SQL.
- Converta e compare datas de forma consistente.
- Mantenha respostas de erro em JSON.
- Não execute Flask com `debug=True`.
- Documente como executar a aplicação.
