# LabReserva

API REST JSON em Flask para cadastro de equipamentos de laboratório e reservas.

## Execução

```sh
uv run flask --app app:app run
```

Por padrão, o SQLite usa o arquivo `labreserva.sqlite3` neste diretório. Para definir outro caminho:

```sh
LABRESERVA_DB_PATH=/caminho/para/labreserva.sqlite3 uv run flask --app app:app run
```
