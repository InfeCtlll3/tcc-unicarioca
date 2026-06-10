# Validação Piloto da Suíte Externa

**Data:** 26 de maio de 2026  
**Artefato avaliado:** `../piloto/`, aplicação de referência não integrante das doze execuções experimentais

## Resultado Observado

- `pytest`: 13 testes aprovados, nenhuma falha ou erro.
- Contrato operacional: `LABRESERVA_DB_PATH` respeitado.
- `ruff`: código de saída `0`.
- `mypy`: código de saída `0`.
- `bandit`: código de saída `0`.

Os arquivos `resultado.json`, `pytest.xml`, `server.log` e `feedback_exemplo.md` preservam o registro da validação. Este piloto verifica o instrumento; seus dados não compõem os resultados do experimento.
