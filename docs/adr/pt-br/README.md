# Decisões de arquitetura (ADRs), em português

Espelho em português das ADRs em [`docs/adr/`](../README.md). A versão em inglês é a
referência; ao mudar uma ADR, atualize as duas no mesmo commit.

Uma ADR registra **uma decisão com alternativas reais**: contexto, decisão, alternativas
descartadas, consequências e, quando houver, a evidência medida. Estado de execução e
pendências ficam em [`docs/plan.md`](../../plan.md), não aqui.

Para mudar uma decisão, escreva uma ADR nova e marque a antiga como "substituída por NNNN".

| ADR | Decisão | Status |
|---|---|---|
| [0001](0001-postgres-pgvector-supabase.md) | PostgreSQL + pgvector num Supabase gratuito | aceita |
| [0002](0002-modelo-de-embedding.md) | `text-embedding-3-small`, 1536 dimensões, cosseno | aceita |
| [0003](0003-chunking-estrutural.md) | Chunking estrutural por item/artigo, com baseline fixo | aceita |
| [0004](0004-fontes-oficiais-e-texto-vigente.md) | Fontes oficiais e indexação só do texto vigente | aceita |
| [0005](0005-indice-vetorial.md) | HNSW parcial por estratégia, com varredura iterativa | aceita |
| [0006](0006-ledger-de-uso-e-teto-de-gasto.md) | Ledger de uso de modelos e teto de gasto | aceita |

Previstas: busca híbrida com RRF e atalho por referência; agente com citações; método de
avaliação.
