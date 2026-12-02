# ADR 0001: PostgreSQL com pgvector num Supabase gratuito

- **Status:** aceita
- **Data:** 2026-12-02

## Contexto

O projeto precisa guardar trechos com embedding (busca vetorial) e texto (busca textual em
português) e combiná-los numa consulta. O Postgres local da máquina de desenvolvimento é
17.5 sem pgvector, e compilar a extensão no Windows exige Visual Studio. O projeto é pessoal
e precisa estar demonstrável em dois dias.

## Decisão

- PostgreSQL 17 com **pgvector** num projeto **Supabase gratuito** de conta pessoal, acessado
  por connection string (`DATABASE_URL`, Session pooler, região São Paulo).
- Busca vetorial e textual na mesma base: `vector(1536)` e `tsvector` gerado na tabela `chunks`.
- **Data API desligada.** O código conecta direto no Postgres; expor as tabelas por REST com a
  chave anônima não traz benefício e abre acesso sem RLS.
- Motor de armazenamento padrão (heap), não OrioleDB.
- `docker-compose.yml` com `pgvector/pgvector:pg17` para quem quiser reproduzir localmente.

## Alternativas consideradas

- **Banco vetorial dedicado (Qdrant, Pinecone, Weaviate):** separa vetor e texto em dois
  sistemas e obriga a fundir resultados na aplicação. Para alguns milhares de trechos não há
  ganho de escala que compense.
- **Postgres local com pgvector compilado:** custo de setup no Windows sem retorno no prazo.
- **Docker local como banco principal:** viável, mas o daemon não estava ativo e um banco
  hospedado facilita a demonstração.
- **OrioleDB (beta no Supabase):** resolve inchaço de tabela sob escrita intensa. A carga
  aqui é de leitura, a escolha é irreversível no projeto e a compatibilidade com pgvector
  não foi verificada.

## Consequências

- O Supabase gratuito pausa após cerca de 7 dias sem uso: reativar antes de uma demonstração.
- A conexão direta do plano gratuito é só IPv6; usar o Session pooler (porta 5432).
- O schema é idempotente (`python -m scripts.apply_schema`) e roda igual no Docker.

## Evidência

`apply_schema` em 2026-12-02: Postgres 17.12, pgvector 0.8.2, tabelas criadas.
