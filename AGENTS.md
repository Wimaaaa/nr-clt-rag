# nr-clt-rag

RAG assistant over Brazilian workplace safety standards (NR-10, NR-11, NR-12) and labour law
(CLT), with structure-aware chunking, hybrid search (pgvector + Postgres full-text, RRF) and
cited answers. Personal project; public sources only.

## Where to read

- State, open items and next step: [`docs/plan.md`](docs/plan.md). Start here.
- Decisions and alternatives: [`docs/adr/`](docs/adr/README.md) (Portuguese mirror in
  `docs/adr/pt-br/`).

## Commands

Python 3.12, environment in `.venv` (`.venv/Scripts/python` on Windows).
On Windows, set `PYTHONIOENCODING=utf-8` to see accents in the console.

```bash
python -m scripts.apply_schema           # apply sql/schema.sql (idempotent)
python -m scripts.apply_sql <file.sql>   # one-off migration in sql/migrations/
python -m src.ingest.download            # download sources, update data/sources.json
python -m src.ingest.extract_nr NR-12    # PDF  -> data/interim/nr-12.jsonl
python -m src.ingest.extract_clt         # HTML -> data/interim/clt.jsonl
python -m scripts.audit_extraction [NR-12 ...] [--save eval/audit.md] [--interim DIR]
python -m src.ingest.chunk NR-12         # items -> structural and fixed chunks
python -m src.index.load NR-12           # embeddings + load (goes through the ledger)
python -m src.retrieval.vector_search "question" [--strategy fixed] [--sources NR-12]
python -m src.retrieval.hybrid_search "question" [--mode vector|hybrid|fulltext] [--no-refs] [--explain] [--full]
python -m src.retrieval.ref_lookup "question"   # exact-reference shortcut alone
python -m src.eval.run [--save eval/results.md] [--only ID ...] [--summary-only]
python -m src.agent.graph ["pergunta"] [--trace]  # cited answer; no question: interactive
python -m src.eval.agent_run [--save eval/agent_results.md] [--only ID ...]
python -m tests.test_ref_lookup          # reference parsing cases (no database)
python -m tests.test_citations           # citation labels and checks (no database)
python -m tests.test_extraction_nr [--update]   # extraction snapshots and known bugs (no database)
python -m scripts.usage                  # spend by operation and model
python -m scripts.bench_hnsw [--save eval/hnsw_bench.md]  # HNSW recall/latency vs exact (scratch table)
```

## Rules

- Code, schema and comments in English. Corpus, refs and citations stay in Portuguese.
- Secrets only in `.env` (outside git); `.env.example` without values.
- Every call to a paid model goes through `src/ledger.py` (registered price and spending cap).
- Index only the text in force; repealed wording never enters the index (ADR 0004).
- After changing an extractor, inspect its output (counts per block, largest and smallest
  items, duplicates), run `scripts.audit_extraction` and `tests.test_extraction_nr`, and read
  the snapshot diff. Extraction errors do not raise; they produce worse answers.
- Schema changes on the live database go through a numbered file in `sql/migrations/`;
  keep `sql/schema.sql` as the full current schema.
- Commit straight to `main`.
- A new decision with real alternatives becomes an ADR (English + `pt-br/`); state goes to
  `docs/plan.md`.
