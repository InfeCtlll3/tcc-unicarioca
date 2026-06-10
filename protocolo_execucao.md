# Protocolo de Execução Experimental - Versão 2 Congelada

## Instrumentos Fixos

- Aplicação: LabReserva, conforme `especificacao_avaliacao.md`.
- Prompt inicial: `prompt_comum.md`, idêntico nas quatro condições.
- Ambiente inicial comum: `ambiente_base/`, com Flask `3.1.3` travado por `uv.lock`.
- Gerador: subagentes ChatGPT/Codex com GPT-5.5 no ambiente Codex.
- Avaliação externa: `pytest 9.0.3`, `ruff 0.15.14`, `mypy 1.20.2` e `bandit 1.9.4`.
- Replicação: três rodadas independentes por condição, totalizando doze implementações finais.

## Isolamento da Geração

Cada rodada será implementada por um subagente separado, com escopo de escrita limitado por instrução ao diretório `codigoteste/controleN/rodadaN`. O subagente receberá somente os arquivos presentes no diretório da rodada:

- `controle1`: `PROMPT.md`, `pyproject.toml`, `uv.lock` e `GERADOR.md`.
- `controle2`: itens de `controle1` mais `AGENTS.md`.
- `controle3`: itens de `controle1` mais `spec.md`.
- `controle4`: itens de `controle1` na geração inicial; depois, `FEEDBACK.md` gerado a partir da avaliação externa.

Os subagentes serão instruídos a não ler `codigoteste/avaliacao/`, `codigoteste/especificacao_avaliacao.md`, `codigoteste/resultados/` nem diretórios de outros controles. Esse isolamento é parte do protocolo. Caso uma rodada viole a regra, a ocorrência deve ser registrada e a rodada deve ser marcada como inválida ou repetida em nova versão do protocolo.

## Regras por Condição

### `controle1` - One-shot

- Usar apenas o prompt comum.
- Não disponibilizar `AGENTS.md`, `spec.md`, relatórios externos ou suíte de avaliação.
- Não executar validação externa durante a implementação.
- Avaliar a solução apenas após o encerramento do subagente.

### `controle2` - `AGENTS.md`, TDD e Ralph Loop

- Usar prompt comum e `AGENTS.md`.
- Permitir que o subagente escreva e execute seus próprios testes locais.
- Limitar o ciclo interno a três refinamentos, conforme o arquivo de instruções.
- Não fornecer a suíte externa nem seus relatórios durante a implementação.
- Avaliar o resultado final pela suíte externa comum; testes autorais não compõem a pontuação final.

### `controle3` - Spec-Driven

- Usar prompt comum e `spec.md`.
- Encerrar após a implementação orientada pela especificação, sem feedback externo posterior.
- Avaliar a solução apenas após o encerramento do subagente.

### `controle4` - Correção por Validação Externa

- Gerar a primeira implementação apenas com o ambiente base e o prompt comum.
- Executar externamente `pytest`, `ruff`, `mypy` e `bandit`.
- Converter os relatórios em `FEEDBACK.md` por meio de `avaliacao/gerar_feedback.py`, sem expor os arquivos da suíte.
- Solicitar correção ao subagente com base apenas em `FEEDBACK.md`.
- Permitir no máximo três correções ou encerrar antes se a validação integral for aprovada.

## Comandos de Avaliação

Avaliação de uma solução arquivada:

```bash
uv run --project codigoteste/avaliacao --frozen python codigoteste/avaliacao/executar_avaliacao.py codigoteste/controle1/rodada1 --output codigoteste/resultados/controle1/rodada1/final
```

Geração de feedback para `controle4`:

```bash
python3 codigoteste/avaliacao/gerar_feedback.py codigoteste/resultados/controle4/rodada1/inicial/resultado.json --output codigoteste/controle4/rodada1/FEEDBACK.md
```

## Registros Necessários

Para cada execução, foram guardados a condição, a rodada, o prompt inicial, arquivos visíveis ao subagente, resposta final do subagente, código final, relatórios da avaliação externa e, em `controle4`, cada `FEEDBACK.md` entregue. Nenhum código foi corrigido manualmente durante a coleta.

Os scripts em `orquestracao/` não integram o mecanismo de coleta da versão 2.
