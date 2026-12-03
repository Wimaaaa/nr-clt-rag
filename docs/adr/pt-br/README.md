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
| [0005](0005-indice-vetorial.md) | HNSW parcial por estratégia, com varredura iterativa | substituída pela 0013 |
| [0006](0006-ledger-de-uso-e-teto-de-gasto.md) | Ledger de uso de modelos e teto de gasto | aceita |
| [0007](0007-busca-hibrida-rrf.md) | Busca híbrida (RRF k = 60), full-text sem acentos, atalho por referência exata | aceita; fusão como padrão substituída pela 0009 |
| [0008](0008-avaliacao-da-busca.md) | Avaliação da busca por refs esperadas, recall@5 e MRR@10 | aceita |
| [0009](0009-busca-padrao-vetor-e-atalho.md) | Busca padrão é vetor + atalho por referência exata, sem full-text | aceita |
| [0010](0010-agente-busca-primeiro-citacoes-verificadas.md) | Agente com grafo de busca primeiro, duas ferramentas e citações verificadas | aceita |
| [0011](0011-extracao-de-nr-em-varios-pdfs.md) | Um extrator de NR para três PDFs: numeração verificada em sequência, formas de anexo, caixa de frase | aceita; tabelas revistas pela 0012 |
| [0012](0012-auditoria-de-extracao-e-tabelas.md) | Auditoria da extração por 5-gramas de palavras, quadros pelas células da tabela, checagem das citações externas | aceita |
| [0013](0013-busca-vetorial-exata.md) | Busca vetorial exata, sem índice HNSW | aceita |
