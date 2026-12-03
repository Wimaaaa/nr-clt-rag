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
- **Higher `ef_search` or `m`.** This trades speed for recall without reaching exactness,
  and it needs a parameter sweep with no gain at this size.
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
