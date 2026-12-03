# Architecture decision records

Portuguese versions: [`pt-br/`](pt-br/README.md). This English version is the reference;
when an ADR changes, update both in the same commit.

An ADR records **one decision with real alternatives**: context, decision, discarded
alternatives, consequences and, when available, measured evidence. Execution state and open
items live in [`docs/plan.md`](../plan.md), not here.

To change a decision, write a new ADR and mark the old one "superseded by NNNN".

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-postgres-pgvector-supabase.md) | PostgreSQL + pgvector on a free Supabase project | accepted |
| [0002](0002-embedding-model.md) | `text-embedding-3-small`, 1536 dimensions, cosine | accepted |
| [0003](0003-structural-chunking.md) | Structural chunking by item/article, with a fixed-size baseline | accepted |
| [0004](0004-official-sources-and-text-in-force.md) | Official sources; index only the text in force | accepted |
| [0005](0005-vector-index.md) | Partial HNSW per strategy, with iterative scan | superseded by 0013 |
| [0006](0006-usage-ledger-and-spending-cap.md) | Model usage ledger and spending cap | accepted |
| [0007](0007-hybrid-search-rrf.md) | Hybrid search (RRF k = 60), accent-insensitive full-text, exact-reference shortcut | accepted; fusion default superseded by 0009 |
| [0008](0008-retrieval-evaluation.md) | Retrieval evaluation by expected refs, recall@5 and MRR@10 | accepted |
| [0009](0009-default-search-vector-and-shortcut.md) | Default search is vector + exact-reference shortcut, without full-text | accepted |
| [0010](0010-agent-retrieve-first-verified-citations.md) | Agent with a retrieve-first graph, two tools and verified citations | accepted |
| [0011](0011-nr-extraction-across-pdfs.md) | One NR extractor for three PDFs: sequence-checked numbering, annex forms, sentence case | accepted; tables revisited by 0012 |
| [0012](0012-extraction-audit-and-tables.md) | Extraction audit by word 5-grams, quadros from table cells, external quote check | accepted |
| [0013](0013-exact-vector-search.md) | Exact vector search, no HNSW index | accepted |
