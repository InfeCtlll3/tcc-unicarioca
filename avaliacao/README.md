# Avaliação Externa Comum

Esta pasta contém a suíte privada construída a partir de `../especificacao_avaliacao.md`. Ela é executada somente fora do processo do agente; em `controle4`, apenas relatórios sanitizados podem ser enviados para correção.

## Instrumentos Fixados

| Ferramenta | Versão no `uv.lock` | Finalidade |
| --- | ---: | --- |
| `pytest` | `9.0.3` | Comportamento HTTP das rotas e regras de reserva. |
| `ruff` | `0.15.14` | Problemas estáticos no código de produção. |
| `mypy` | `1.20.2` | Consistência de tipos a partir de `app.py`. |
| `bandit` | `1.9.4` | Padrões de segurança no código de produção. |

## Arquivos

- `tests/test_api.py`: 13 testes funcionais caixa-preta via HTTP.
- `executar_avaliacao.py`: inicia a aplicação com banco temporário e coleta relatórios.
- `gerar_feedback.py`: converte relatórios em feedback sanitizado para `controle4`.
- `piloto/`: aplicação de referência usada somente para validar a suíte.
- `validacao_piloto/`: relatórios reais da validação do instrumento.

A avaliação copia cada aplicação para uma área temporária, ignora bancos anteriores e exige `app.py:app`, `uv.lock` e suporte a `LABRESERVA_DB_PATH`. Os testes e dependências da aplicação não são incluídos nas medidas estáticas de código de produção.
