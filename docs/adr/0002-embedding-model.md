# ADR 0002: Embedding model text-embedding-3-small

- **Status:** accepted
- **Date:** 2026-12-02

## Context

The corpus is regulatory text in Portuguese (NRs and the CLT). Questions mix the
regulation's vocabulary ("dispositivo de parada de emergência") with paraphrases ("botão
vermelho de desligar"). The budget is personal and small (USD 5 of credit).

## Decision

- OpenAI **`text-embedding-3-small`**, **1536 dimensions**, **cosine** distance.
- The model is recorded on every row (`chunks.embedding_model`) and in `EMBEDDING_MODEL`.
  Changing models requires re-embedding everything.
- Every call goes through the ledger ([ADR 0006](0006-usage-ledger-and-spending-cap.md)).

## Alternatives considered

- **`text-embedding-3-large` (3072 dimensions):** pgvector's HNSW index accepts up to 2000
  dimensions for `vector`. It would need `halfvec` or the `dimensions` parameter to reduce
  size, at 6.5 times the cost, with no evidence of gain on this corpus.
- **Local multilingual model (bge-m3, multilingual-e5) via sentence-transformers:** free,
  but pulls PyTorch (about 2 GB) and runs on CPU. Kept as an optional comparison, first to be
  cut if time runs short.
- **Reducing 3-small dimensions (`dimensions=512`):** text-embedding-3 models support
  truncation with little loss. Unnecessary at this volume (about 6 KB per vector).

## Consequences

- Negligible cost: loading NR-12 in both strategies (244k tokens) cost USD 0.0049.
- Vectors are normalized, so cosine and inner product give the same ranking. Index and query
  use `vector_cosine_ops` and `<=>`; operator and operator class must match.
- Cosine similarity is not calibrated (0.80 for a question in the regulation's vocabulary,
  0.54 for a paraphrase). Do not use a fixed threshold to decide "not found".
