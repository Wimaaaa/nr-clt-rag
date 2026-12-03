# ADR 0005: Partial HNSW index per strategy, with iterative scan

- **Status:** superseded by [0013](0013-exact-vector-search.md)
- **Date:** 2026-12-02

## Context

Vector search orders by cosine distance. Without an index, Postgres compares the question
with every row (exact, O(n)). Approximate (ANN) indexes trade a little recall for speed.
Searches filter by chunking strategy and sometimes by source. pgvector's HNSW applies the
`WHERE` after finding the neighbours: with a selective filter, a query can return fewer than
k rows.

## Decision

- **HNSW** with `vector_cosine_ops`, default parameters (`m = 16`, `ef_construction = 64`).
- **One partial index per strategy** (`where strategy = 'structural'` and `'fixed'`): the
  strategy filter is built into the index.
- At query time: `hnsw.ef_search = 100` and `hnsw.iterative_scan = relaxed_order`
  (pgvector ≥ 0.8), so filtering by source does not reduce the number of results.
- GIN on `tsv` and B-tree on `(strategy, source, ref)`.

## Alternatives considered

- **IVFFlat:** fast to build and light on memory, but needs data to train its centroids
  (`lists`) and degrades as data changes. Worse recall/speed trade-off.
- **No index (exact search):** what the planner picks at this scale (see Evidence). The index
  stays because it is the design that scales, and it costs little.
- **A single index with post-filtering:** loses results when the filter is selective.
- **Quantization (`halfvec`, binary) or DiskANN:** worthwhile at millions of vectors.

## Consequences

- With about 1000 rows per strategy the planner prefers exact search; HNSW comes into use
  as the volume grows.
- Exact search has 100% recall by definition; the evaluation measures chunking and embedding
  quality, not the index.

## Evidence

`EXPLAIN ANALYZE` on 2026-12-02 (NR-12, 997 structural chunks): the planner chose a full scan
plus sort, 6.5 ms. With `enable_sort = off` and `enable_seqscan = off` it used the structural
HNSW index, 0.7 ms, and returned the same 20 results as exact search (recall@20 = 1.00).
