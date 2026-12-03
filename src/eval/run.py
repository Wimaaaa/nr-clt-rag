"""Retrieval evaluation: recall@5 and MRR@10 over eval/questions.jsonl, per configuration.

Usage: python -m src.eval.run [--only ID ...] [--save eval/results.md]
       [--questions eval/external_questions.jsonl]

A result is a hit when any of its metadata.refs equals one of the question's expected refs
(the expected refs are alternatives: any one answers the question). No source filter: a real
user does not say which regulation to search. Question embeddings are computed once, in one
ledger-recorded call, and reused by every configuration.
"""
import argparse
import json
import uuid
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from src.index.embeddings import count_tokens, embed
from src.retrieval.fulltext_search import NORMALIZATION
from src.retrieval.hybrid_search import search
from src.retrieval.vector_search import connect

QUESTIONS = Path("eval/questions.jsonl")
STRATEGIES = ("structural", "fixed")
# (label, mode, exact-reference shortcut on)
MODES = (("vector", "vector", False), ("fulltext", "fulltext", False),
         ("hybrid-no-refs", "hybrid", False), ("vector+refs", "vector", True),
         ("hybrid", "hybrid", True))
RECALL_AT = 5
DEPTH = 10  # results fetched per question; MRR counts a first hit down to this rank


@dataclass
class Outcome:
    rank: int | None      # position of the first hit, 1-based; None if not in the top DEPTH
    context_tokens: int   # tokens of the top RECALL_AT chunks: what an answer prompt would carry


def load_questions(only: list[str] | None, path: Path = QUESTIONS) -> list[dict]:
    qs = [json.loads(l) for l in Path(path).open(encoding="utf-8") if l.strip()]
    ids = [q["id"] for q in qs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicated question id")
    return [q for q in qs if not only or q["id"] in only]


def check_expected(conn, questions: list[dict]) -> None:
    """Every expected ref must exist in some chunk of each strategy; a question that cannot
    be answered would lower the score and hide the error in the answer key."""
    missing = []
    for strategy in STRATEGIES:
        for q in questions:
            for ref in q["expected"]:
                found = conn.execute(
                    "select 1 from chunks where strategy = %s and metadata->'refs' ? %s limit 1",
                    (strategy, ref)).fetchone()
                if not found:
                    missing.append((strategy, q["id"], ref))
    if missing:
        raise SystemExit(f"expected refs with no chunk: {missing}")


def evaluate(conn, q: dict, vector, strategy: str, mode: str, refs: bool,
             ft_norm: int) -> Outcome:
    results = search(conn, q["question"], strategy, None, DEPTH, mode, refs, vector=vector,
                     ft_norm=ft_norm)
    expected = set(q["expected"])
    rank = next((i for i, r in enumerate(results, start=1) if expected & set(r.refs)), None)
    tokens = sum(count_tokens(r.content) for r in results[:RECALL_AT])
    return Outcome(rank, tokens)


def summarize(outcomes: list[Outcome]) -> dict:
    n = len(outcomes)
    return {
        "recall": sum(o.rank is not None and o.rank <= RECALL_AT for o in outcomes) / n,
        "mrr": sum(1 / o.rank for o in outcomes if o.rank) / n,
        "tokens": sum(o.context_tokens for o in outcomes) / n,
    }


def report(questions: list[dict], table: dict[tuple[str, str], list[Outcome]]) -> str:
    configs = list(table)
    kinds = sorted({q["kind"] for q in questions})
    count = {k: sum(q["kind"] == k for q in questions) for k in kinds}
    lines = [f"{len(questions)} questions; " + ", ".join(f"{count[k]} {k}" for k in kinds), "",
             f"| strategy | mode | recall@{RECALL_AT} | MRR@{DEPTH} | tokens top {RECALL_AT} | "
             + " | ".join(f"recall {k}" for k in kinds) + " |",
             "|---|---|---|---|---|" + "---|" * len(kinds)]
    for strategy, mode in configs:
        outs = table[strategy, mode]
        s = summarize(outs)
        by_kind = defaultdict(list)
        for q, o in zip(questions, outs):
            by_kind[q["kind"]].append(o)
        lines.append(f"| {strategy} | {mode} | {s['recall']:.2f} | {s['mrr']:.2f} | "
                     f"{s['tokens']:.0f} | "
                     + " | ".join(f"{summarize(by_kind[k])['recall']:.2f}" for k in kinds) + " |")

    lines += ["", "Rank of the first hit per question (`-`: not in the top "
              f"{DEPTH}). Columns: s = structural, f = fixed; v = vector, ft = fulltext, "
              "hn = hybrid-no-refs, vr = vector+refs, h = hybrid.", ""]
    short = {"structural": "s", "fixed": "f", "vector": "v", "fulltext": "ft",
             "hybrid-no-refs": "hn", "vector+refs": "vr", "hybrid": "h"}
    header = [f"{short[s]}.{short[m]}" for s, m in configs]
    lines += ["| question | kind | " + " | ".join(header) + " |",
              "|---|---|" + "---|" * len(header)]
    for i, q in enumerate(questions):
        cells = [str(table[c][i].rank or "-") for c in configs]
        lines.append(f"| {q['id']} | {q['kind']} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--only", nargs="*", help="question ids to run")
    p.add_argument("--save", help="write the report to this markdown file")
    p.add_argument("--ft-norm", type=int, default=NORMALIZATION,
                   help="ts_rank_cd normalization flags (see fulltext_search.py)")
    p.add_argument("--summary-only", action="store_true", help="omit the per-question table")
    p.add_argument("--questions", default=str(QUESTIONS),
                   help="answer key (default eval/questions.jsonl; the external key is kept "
                        "apart so the curated figures stay comparable)")
    a = p.parse_args()

    questions = load_questions(a.only, a.questions)
    with connect() as conn:
        check_expected(conn, questions)
        vectors = embed([q["question"] for q in questions], "embedding_eval",
                        run_id=f"eval-{uuid.uuid4().hex[:8]}")
        table = {(s, label): [evaluate(conn, q, v, s, mode, refs, a.ft_norm)
                              for q, v in zip(questions, vectors)]
                 for s in STRATEGIES for label, mode, refs in MODES}
    text = f"Full-text normalization: {a.ft_norm}. " + report(questions, table)
    print(text.split("\n\nRank of")[0] if a.summary_only else text)
    if a.save:
        Path(a.save).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
