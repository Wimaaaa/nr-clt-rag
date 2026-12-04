"""HNSW recall/latency sweep against exact search (ADR 0013).

Usage: python -m scripts.bench_hnsw [--save eval/hnsw_bench.md] [--keep]

Copies the structural chunk vectors into a scratch table (bench_hnsw), so the live `chunks`
table and the agent are never touched, and measures, for the curated and the external
answer keys together:

- exact search (sequential scan, no index) as the reference;
- HNSW indexes built with different (m, ef_construction), each queried with several
  hnsw.ef_search values.

Per configuration: overlap of the top 10 with the exact top 10, questions whose expected
chunk the exact search ranks in the top 10 but the index loses (the failure behind
ADR 0013), recall@5 of the expected refs, and server-side execution time from
EXPLAIN ANALYZE (network round trips to the database are excluded). Prepared statements
are disabled on this connection, so every query is planned with its actual values.

Question embeddings: one ledger-recorded call. The scratch table is dropped at the end
unless --keep.
"""
import argparse
import json
import statistics
import time
import uuid
from pathlib import Path

from src.eval.run import load_questions
from src.index.embeddings import embed
from src.retrieval.vector_search import connect

KEYS = (Path("eval/questions.jsonl"), Path("eval/external_questions.jsonl"))
INDEXES = ((16, 64), (32, 128))          # (m, ef_construction); 16/64 is pgvector's default
EF_SEARCH = (10, 20, 40, 100, 200, 400)  # 40 is pgvector's default
DEPTH = 10
RECALL_AT = 5

SEARCH = "select id, refs from bench_hnsw order by embedding <=> %s limit %s"


def setup(conn) -> int:
    conn.execute("drop table if exists bench_hnsw")
    conn.execute("""
        create table bench_hnsw as
        select id, metadata->'refs' as refs, embedding
        from chunks where strategy = 'structural'""")
    conn.execute("alter table bench_hnsw add primary key (id)")
    conn.execute("analyze bench_hnsw")
    return conn.execute("select count(*) from bench_hnsw").fetchone()[0]


def run_queries(conn, vectors, expect_index: bool) -> list[dict]:
    """Top DEPTH ids and refs plus server execution time (ms) for each question."""
    plan = conn.execute("explain (format json) " + SEARCH, (vectors[0], DEPTH)).fetchone()[0]
    uses_index = "bench_hnsw_emb" in json.dumps(plan)
    if uses_index != expect_index:
        raise SystemExit(f"plan {'uses' if uses_index else 'does not use'} the index: {plan}")
    out = []
    for v in vectors:
        rows = conn.execute(SEARCH, (v, DEPTH)).fetchall()
        analyzed = conn.execute("explain (analyze, format json) " + SEARCH,
                                (v, DEPTH)).fetchone()[0]
        out.append({"ids": [r[0] for r in rows], "refs": [set(r[1]) for r in rows],
                    "ms": analyzed[0]["Execution Time"]})
    return out


def first_hit(result: dict, expected: set[str]) -> int | None:
    return next((i for i, refs in enumerate(result["refs"], start=1) if expected & refs), None)


def score(questions, exact, results) -> dict:
    overlap, lost, hits = [], [], 0
    for q, ex, r in zip(questions, exact, results):
        overlap.append(len(set(ex["ids"]) & set(r["ids"])) / DEPTH)
        expected = set(q["expected"])
        if first_hit(ex, expected) and not first_hit(r, expected):
            lost.append(q["id"])
        rank = first_hit(r, expected)
        hits += bool(rank and rank <= RECALL_AT)
    ms = [r["ms"] for r in results]
    return {"overlap": statistics.mean(overlap), "lost": lost,
            "recall": hits / len(questions), "median_ms": statistics.median(ms),
            "p95_ms": statistics.quantiles(ms, n=20)[18]}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--save", help="write the report to this markdown file")
    p.add_argument("--keep", action="store_true", help="keep the bench_hnsw table")
    a = p.parse_args()

    questions = [q for path in KEYS for q in load_questions(None, path)]
    vectors = embed([q["question"] for q in questions], "embedding_eval",
                    run_id=f"hnsw-{uuid.uuid4().hex[:8]}")

    rows_out = []
    with connect() as conn:
        conn.autocommit = True
        conn.prepare_threshold = None
        try:
            n = setup(conn)
            print(f"{n} structural vectors, {len(questions)} questions")
            exact = run_queries(conn, vectors, expect_index=False)
            rows_out.append(("exact", "-", "-", "-", score(questions, exact, exact)))

            for m, efc in INDEXES:
                conn.execute("drop index if exists bench_hnsw_emb")
                t0 = time.perf_counter()
                conn.execute(f"create index bench_hnsw_emb on bench_hnsw using hnsw "
                             f"(embedding vector_cosine_ops) with (m = {m}, "
                             f"ef_construction = {efc})")
                build_s = time.perf_counter() - t0
                size = conn.execute(
                    "select pg_size_pretty(pg_relation_size('bench_hnsw_emb'))").fetchone()[0]
                conn.execute("set enable_seqscan = off")  # the index path is what we measure
                for ef in EF_SEARCH:
                    conn.execute(f"set hnsw.ef_search = {ef}")
                    res = run_queries(conn, vectors, expect_index=True)
                    s = score(questions, exact, res)
                    rows_out.append((f"m={m}, ef_construction={efc}", f"{build_s:.1f} s",
                                     size, ef, s))
                    print(f"m={m} efc={efc} ef_search={ef}: overlap {s['overlap']:.3f}, "
                          f"lost {len(s['lost'])}, recall@5 {s['recall']:.3f}, "
                          f"median {s['median_ms']:.2f} ms")
                conn.execute("reset enable_seqscan")
        finally:
            if not a.keep:
                conn.execute("drop table if exists bench_hnsw")

    lines = [f"{n} structural vectors (1536 dimensions), {len(questions)} questions "
             f"(curated + external keys). Exact search is the reference. Times are server-side "
             f"execution (EXPLAIN ANALYZE), without network.", "",
             "| index | build | size | ef_search | top-10 overlap with exact | expected chunk "
             f"lost from top {DEPTH} | recall@{RECALL_AT} | median ms | p95 ms |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name, build, size, ef, s in rows_out:
        lines.append(f"| {name} | {build} | {size} | {ef} | {s['overlap']:.3f} | "
                     f"{len(s['lost'])} | {s['recall']:.3f} | {s['median_ms']:.2f} | "
                     f"{s['p95_ms']:.2f} |")
    lost = {(name, ef): s["lost"] for name, _, _, ef, s in rows_out if s["lost"]}
    if lost:
        lines += ["", "Questions lost by the index (expected chunk in the exact top "
                  f"{DEPTH}, not in the index's):", ""]
        lines += [f"- {name}, ef_search {ef}: {', '.join(ids)}" for (name, ef), ids in lost.items()]
    text = "\n".join(lines)
    print("\n" + text)
    if a.save:
        Path(a.save).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
