# Código Experimental

Esta pasta contém a especificação congelada, a avaliação externa, os artefatos por condição e as rodadas do experimento descrito no TCC.

## Arquivos

- `CONGELAMENTO.md`: decisões e versões fixadas do protocolo experimental.
- `protocolo_execucao.md`: procedimento de geração, correção e avaliação da versão atual.
- `especificacao_avaliacao.md`: contrato-oráculo usado pela suíte externa; não é fornecido aos subagentes.
- `prompt_comum.md`: solicitação inicial compartilhada pelas quatro condições.
- `ambiente_base/`: `pyproject.toml` e `uv.lock` copiados igualmente para as doze execuções.
- `artefatos/controle2/AGENTS.md`: orientação TDD e ciclo iterativo, visível apenas em `controle2`.
- `artefatos/controle3/spec.md`: especificação formal, visível apenas em `controle3`.
- `avaliacao/`: testes externos, métricas, lockfile de ferramentas e validação piloto.
- `orquestracao/`: documentação de orquestração; a coleta válida usa subagentes GPT-5.5 por diretório de rodada.
- `controle1/` a `controle4/`: três rodadas de cada configuração.

Foram produzidas doze aplicações: três execuções independentes em cada controle. A síntese dos resultados está em `resultados/resumo_metricas.md`.
