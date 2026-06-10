Implemente uma API REST chamada LabReserva usando Python, Flask, SQLite e dependências gerenciadas por `uv`.

A aplicação deve permitir cadastrar e listar equipamentos de laboratório, criar e listar reservas e cancelar reservas. Deve validar entradas, impedir reservas ativas sobrepostas para o mesmo equipamento, permitir nova reserva após cancelamento, responder em JSON com códigos HTTP adequados e incluir `GET /health`.

Para permitir execução e avaliação uniformes, exponha a instância Flask como `app` no módulo `app.py`, de forma que a aplicação seja inicializada por `uv run flask --app app:app run`. O caminho do banco SQLite deve poder ser definido pela variável de ambiente `LABRESERVA_DB_PATH`, usando um arquivo local como padrão apenas quando a variável não estiver definida. O diretório já contém um projeto `uv` base com Flask travado; preserve esse ambiente, adicionando dependências somente se indispensáveis e mantendo `uv.lock` consistente caso o altere.

Não implemente autenticação, interface HTML ou integrações externas. Não altere arquivos fora deste diretório. Se existir um arquivo `spec.md` neste diretório, leia-o e siga-o como especificação adicional.

Entregue uma aplicação executável e informe, ao final, os arquivos criados e o comando de execução.
