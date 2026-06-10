# Congelamento do Protocolo Experimental - Versão 2

**Data de congelamento:** 28 de maio de 2026  
**Aplicação:** LabReserva, API Flask para reservas de equipamentos de laboratório  
**Gerador:** subagentes ChatGPT/Codex com GPT-5.5 no ambiente Codex  
**Ambiente:** Python com dependências gerenciadas por `uv`  
**Replicação:** três rodadas independentes por condição, totalizando doze soluções avaliadas

## Escopo da Versão 2

A versão 2 fixa o gerador como subagentes ChatGPT/Codex com GPT-5.5, mantendo constantes a aplicação, o ambiente base, a suíte externa e as três rodadas por condição. Apenas os artefatos e ciclos disponíveis ao agente variam entre os controles.

## Decisões Congeladas

| Condição | Configuração congelada |
| --- | --- |
| `controle1` | Um único prompt, em estilo *one-shot*, sem feedback, sem `AGENTS.md` e sem execução de validação durante a implementação. |
| `controle2` | Arquivo `AGENTS.md` orientando desenvolvimento dirigido por testes e ciclo iterativo no estilo *Ralph loop*, com testes criados pelo próprio agente. |
| `controle3` | Desenvolvimento orientado por especificação, com arquivo `spec.md` contendo rotas, contratos, boas práticas e esquema do banco. |
| `controle4` | Geração inicial por prompt comum e até três correções guiadas por relatórios externos de `pytest`, `ruff`, `mypy` e `bandit`. |

## Contrato Operacional Comum

Antes da coleta foi incluído, igualmente para todas as condições, um contrato mínimo para avaliação caixa-preta: a solução deve expor `app.py:app`, executar por `uv run flask --app app:app run` e aceitar `LABRESERVA_DB_PATH` para receber um banco vazio de avaliação. Todas as rodadas também começam com `ambiente_base/pyproject.toml` e `ambiente_base/uv.lock`, que fixam Flask `3.1.3`.

Esse complemento não fornece regras de negócio adicionais a uma condição específica; ele elimina variação de inicialização, dependências e localização do banco na medição final.

## Regra de Validade

As doze soluções finais serão avaliadas pela mesma especificação-oráculo e pela mesma suíte externa. O oráculo está em `especificacao_avaliacao.md` e não deve ser copiado para os diretórios entregues aos subagentes. A condição `controle3` recebe sua própria especificação visível por desenho experimental.

As condições comparam fluxos completos de desenvolvimento e não isolam causalmente cada mecanismo individual. Alterações na aplicação, no gerador, nos artefatos visíveis, nos limites de interação ou na suíte após o início da coleta constituem uma nova versão do protocolo.

## Plano de Replicação

Serão executadas três rodadas independentes para cada uma das quatro configurações, produzindo doze implementações avaliadas. Cada rodada parte de seu próprio diretório em `codigoteste/controleN/rodadaN` e não compartilha código gerado com outra execução.

```text
controle1/rodada1/  controle1/rodada2/  controle1/rodada3/
controle2/rodada1/  controle2/rodada2/  controle2/rodada3/
controle3/rodada1/  controle3/rodada2/  controle3/rodada3/
controle4/rodada1/  controle4/rodada2/  controle4/rodada3/
```

Cada subagente recebe instrução explícita para trabalhar somente no diretório de sua rodada, não consultar a suíte externa, não consultar o oráculo e não modificar artefatos de outras condições.

## Ferramentas Fixadas

Os lockfiles produzidos antes da coleta registram as versões efetivamente resolvidas:

| Instrumento | Versão |
| --- | ---: |
| Flask do ambiente base | `3.1.3` |
| `pytest` | `9.0.3` |
| `ruff` | `0.15.14` |
| `mypy` | `1.20.2` |
| `bandit` | `1.9.4` |

## Isolamento e Validação Preparatória

Em 26 de maio de 2026 foram validados: a suíte externa sobre a aplicação-piloto, com `13` testes aprovados e retornos zero para `ruff`, `mypy` e `bandit`; o contrato operacional `app.py:app`; o uso de `LABRESERVA_DB_PATH`; e os lockfiles de ambiente.

Na versão 2, o isolamento passa a ser operacional e instrucional: cada subagente recebe apenas o diretório da rodada e os artefatos visíveis daquela condição. Nenhum código será corrigido manualmente durante a coleta.
