# ADR 0013: Exact vector search, no HNSW index

- **Status:** accepted; supersedes [0005](0005-vector-index.md)
- **Date:** 2026-12-04

## Context

ADR 0005 created one partial HNSW index per strategy. At the time, with about 1000 rows per
strategy, the planner preferred an exact scan, so the index was never used. After the NR-10,
NR-11 and full CLT loads the structural strategy holds 2223 rows, and the planner switched
to the index.

The external answer key from phase 9 exposed the switch. The agent missed four NR-11
Anexo I questions even though the retrieval evaluation ranked the expected chunk first. Two
measurements behaved differently:

- **The agent** opens a connection and runs one or two searches, so it gets a custom plan:
  the HNSW index.
- **The retrieval evaluation** runs hundreds of searches on one connection. After five
  executions psycopg prepares the statement. The generic plan cannot prove that the
  `strategy` parameter matches the partial index's predicate, so it scans every row.

In other words, the evaluation measured exact search and the agent used the approximate
index. The same question gave a different top 10 depending on how many queries ran before
it on the connection. This is also the likely cause of the run-to-run variation noted
in phase 6.

## Decision

Drop both HNSW indexes (`sql/migrations/005_drop_hnsw.sql`). Vector search is an exact scan
plus sort. Remove the `hnsw.*` session settings from `search_vector`.

## Alternatives considered

- **Keep HNSW, `REINDEX` after every load.** The indexes were bloated by repeated
  delete-and-reload: 28 MB rebuilt to 17 MB. A rebuild cut the losses from 11 to 4 of
  236 questions, which still leaves the approximate index losing answers that exact search
  finds. It is also one more step to forget.
- **Higher `ef_search` or `m`.** Measured afterwards (sweep below): with `m = 32`,
  `ef_construction = 128` and `ef_search ≥ 200` the index loses no question and is about
  7 times faster than exact search (1.8 ms against 13 ms). Not adopted at this size: the
  gain is 11 ms inside a 3 s answer, and the index adds parameters to keep tuned, a rebuild
  after reloads and a plan that differs between prepared and unprepared statements. It is
  the configuration to start from when the corpus grows.
- **Exact search through `enable_indexscan = off` per session.** This would also disable the
  GIN full-text index and the B-tree used by the reference shortcut on that connection.
- **Disable prepared statements** (`prepare_threshold = None`). This makes the evaluation
  match the agent, but both would then measure the approximate index.

## Consequences

- One plan everywhere, so the evaluation measures what the agent gets, and runs are
  deterministic for the same embeddings.
- Search is about 15 ms (structural) and 7 ms (fixed) of server time, against 1 ms with
  HNSW. That is noise next to a 3.5 s answer.
- Exact scan grows linearly. At tens of thousands of chunks per strategy, revisit an ANN
  index, and evaluate it with a connection that does not prepare statements, so the index
  is actually measured.

## Evidence

Measured on 2026-12-04 over 236 questions: the external key's 181 plus the curated 55.
Expected chunk in the exact top 10 but not in the HNSW top 10:

| Index state | Questions lost | Mean top-10 overlap with exact |
|---|---|---|
| HNSW as loaded | 11 (clt-05, clt-11, clt-15, nr10-23, nr10-24, nr11-12, nr11-13, nr11-14, nr11-16, nr12-body-30, clt-rest-between-shifts) | 9.55 |
| HNSW after `REINDEX` | 4 | 9.78 |
| No index | 0 | 10.00 |

`nr11-14` ("Quantos fueiros…"): HNSW returned only NR-12 Anexo VIII chunks, while exact
search ranks NR-11 Anexo I 2.1.3 first. `EXPLAIN ANALYZE`: HNSW 1.1 ms, exact 15.1 ms.

### Parameter sweep (2026-12-04)

`python -m scripts.bench_hnsw --save eval/hnsw_bench.md`: the 2223 structural vectors copied
to a scratch table, freshly built indexes (no partial predicate, no bloat), prepared
statements off, the same 236 questions, server execution time from `EXPLAIN ANALYZE`.
Full table and the lost questions in [`eval/hnsw_bench.md`](../../eval/hnsw_bench.md).

| index | ef_search | top-10 overlap | questions lost | recall@5 | median ms |
|---|---|---|---|---|---|
| none (exact) | — | 1.000 | 0 | 0.919 | 13.2 |
| m 16, ef_construction 64 (default) | 40 (default) | 0.946 | 15 | 0.864 | 0.6 |
| m 16, ef_construction 64 | 100 (what `search_vector` used) | 0.963 | 8 | 0.886 | 1.0 |
| m 16, ef_construction 64 | 200 | 0.987 | 3 | 0.907 | 1.5 |
| m 16, ef_construction 64 | 400 | 0.996 | 1 | 0.915 | 2.1 |
| m 32, ef_construction 128 | 40 | 0.978 | 3 | 0.907 | 0.8 |
| m 32, ef_construction 128 | 200 | 0.998 | 0 | 0.919 | 1.8 |

- **pgvector's defaults lose 15 of 236 questions** and 5.5 points of recall@5. At the
  `ef_search = 100` the project used, a fresh index loses 8, between the 11 of the bloated
  index and the 4 after `REINDEX`. The old index also differed (partial predicate,
  `iterative_scan`), so the comparison is rough, but bloat alone does not explain the
  losses. 1536-dimension vectors of similar legal text are hard for a sparse
  graph.
- **A denser graph beats searching more of a sparse one.** `m = 32` at `ef_search = 40`
  matches `m = 16` at 200 (3 lost each) in half the time. Build time doubles (1.1 s to
  2.5 s), which is irrelevant here.
- **Index recall has to be measured on the corpus.** The defaults are a starting point, not
  a guarantee: here they cost one question in sixteen.
