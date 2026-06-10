# Especificação da Tarefa Experimental: LabReserva

## Objetivo

Implementar uma API REST em Flask para gerenciar equipamentos e reservas de um laboratório de engenharia, usando Python e SQLite.

## Requisitos Funcionais

- Disponibilizar `GET /health` com resposta JSON indicando que o serviço está disponível.
- Disponibilizar `POST /equipamentos` para cadastrar equipamento com `nome` e `descricao`.
- Disponibilizar `GET /equipamentos` para listar equipamentos cadastrados.
- Disponibilizar `POST /reservas` com `equipamento_id`, `responsavel`, `inicio` e `fim`.
- Disponibilizar `GET /reservas` para listar reservas registradas.
- Disponibilizar `PATCH /reservas/<id>/cancelar` para cancelar uma reserva existente.
- Rejeitar reserva para equipamento inexistente.
- Rejeitar horários inválidos ou intervalos em que `fim` não seja posterior a `inicio`.
- Rejeitar sobreposição de reservas ativas para o mesmo equipamento.
- Permitir nova reserva em intervalo de uma reserva cancelada.

## Restrições Técnicas

- Utilizar Flask e Python com dependências gerenciadas por `uv`.
- Persistir dados em SQLite.
- Receber e retornar JSON.
- Utilizar códigos HTTP apropriados para sucesso, erro de validação e recurso inexistente.
- Não ativar modo de depuração na inicialização da aplicação.
- Não construir consultas SQL concatenando diretamente dados recebidos nas requisições.
- Incluir instruções mínimas para executar a aplicação.

## Critérios de Aceitação

A solução será medida por uma suíte externa de testes, por `ruff`, `mypy` e `bandit`, além de checklist dos requisitos acima. O modelo não deverá modificar a especificação ou os instrumentos externos de avaliação.
