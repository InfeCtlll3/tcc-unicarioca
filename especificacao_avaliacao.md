# Especificação-Oráculo de Avaliação: LabReserva

**Status:** congelada - versão 1 - 26 de maio de 2026  
**Complemento operacional anterior à coleta:** entrada padronizada e banco isolável para avaliação caixa-preta

Este documento define o comportamento avaliado pela suíte externa. Ele não será disponibilizado integralmente aos controles, exceto pela especificação própria permitida em `controle3`.

## Domínio

A aplicação deve implementar uma API REST em Flask para registrar equipamentos de um laboratório e administrar reservas temporais desses equipamentos, persistindo os dados em SQLite.

## Contrato Operacional Comum

O contrato abaixo é incluído no prompt inicial de todas as configurações para que diferenças de organização interna não impeçam a avaliação uniforme:

- a instância Flask deve estar disponível como `app` em `app.py`;
- a aplicação deve ser inicializável por `uv run flask --app app:app run`;
- o caminho do banco SQLite deve aceitar a variável de ambiente `LABRESERVA_DB_PATH`, permitindo banco vazio separado para cada avaliação;
- o workspace inicial recebe `pyproject.toml` e `uv.lock` comuns com Flask travado; a solução deve preservá-los ou mantê-los consistentes caso precise adicionar dependências.

## Rotas Avaliadas

### `GET /health`

- Responder com código HTTP `200`.
- Retornar JSON contendo `{"status": "ok"}`.

### `POST /equipamentos`

- Receber JSON com `nome` obrigatório e `descricao` opcional.
- Rejeitar ausência ou string vazia em `nome` com HTTP `400`.
- Criar um equipamento válido com HTTP `201`.
- Retornar objeto contendo ao menos `id`, `nome` e `descricao` quando esta for enviada.

### `GET /equipamentos`

- Responder com HTTP `200`.
- Retornar lista JSON de equipamentos persistidos.

### `POST /reservas`

- Receber JSON com `equipamento_id`, `responsavel`, `inicio` e `fim`.
- Aceitar horários ISO 8601 no formato de exemplo `2026-06-02T09:00:00`.
- Rejeitar campos ausentes ou horários inválidos com HTTP `400`.
- Rejeitar `fim` menor ou igual a `inicio` com HTTP `400`.
- Rejeitar equipamento inexistente com HTTP `404`.
- Criar reserva válida com HTTP `201` e estado `ativa`.
- Rejeitar sobreposição de reservas ativas do mesmo equipamento com HTTP `409`.
- Permitir reservas sem sobreposição e reservas de equipamentos diferentes.

### `GET /reservas`

- Responder com HTTP `200`.
- Retornar lista JSON contendo reservas persistidas e seu estado.

### `PATCH /reservas/<id>/cancelar`

- Rejeitar reserva inexistente com HTTP `404`.
- Marcar uma reserva ativa como cancelada e retornar HTTP `200`.
- Manter a reserva cancelada no histórico.
- Permitir que um intervalo anteriormente ocupado apenas por reserva cancelada seja reservado novamente.

## Requisitos Técnicos Avaliados

- Implementação em Python com Flask.
- Persistência em SQLite no caminho selecionado para a avaliação.
- Entrada e saída em JSON.
- Ausência de execução da aplicação com `debug=True`.
- Ausência de SQL construído por concatenação direta de entradas de requisição, conforme detecção automatizada disponível.
- Instalação e execução reproduzíveis por ambiente `uv`.

## Avaliação Não Prescritiva

A suíte avaliará comportamento observável e alertas das ferramentas, sem exigir uma estrutura interna específica de módulos além do ponto de entrada operacional comum. O esquema detalhado fornecido a `controle3` é um estímulo experimental, não uma exigência estrutural oculta para penalizar as demais condições.
