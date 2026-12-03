"""Search entry point: exact-reference shortcut, then vector, full-text or both merged by RRF.

Usage: python -m src.retrieval.hybrid_search "question" [--strategy fixed] [--sources NR-12]
           [-k 5] [--mode vector|hybrid|fulltext] [--no-refs] [--explain]

The default is vector + shortcut (ADR 0009): on the evaluation set, full-text fused by RRF
lowered the rank of right answers. The hybrid and full-text modes stay for comparison.

Reciprocal Rank Fusion: score(d) = sum over lists of 1 / (RRF_K + rank of d in that list).
It uses only ranks, so the cosine similarity (~0.3 to 0.7) and ts_rank_cd (unbounded) never
have to be put on the same scale. Chunks the question names ("art. 482") are pinned first.
"""
import argparse

import numpy as np

from src.retrieval.fulltext_search import NORMALIZATION, search_fulltext
from src.retrieval.ref_lookup import search_refs
from src.retrieval.vector_search import Result, connect, embed_question, search_vector

RRF_K = 60   # Cormack et al. (2009); larger values flatten the gap between nearby ranks
DEPTH = 20   # candidates taken from each list before fusion
MODES = ("hybrid", "vector", "fulltext")
DEFAULT_MODE = "vector"  # ADR 0009


def rrf(lists: dict[str, list[Result]], k: int = RRF_K) -> list[Result]:
    merged: dict[int, Result] = {}
    for name, results in lists.items():
        for rank, r in enumerate(results, start=1):
            m = merged.setdefault(r.id, Result(r.id, r.source, r.ref, r.refs, r.hierarchy,
                                               r.content, 0.0))
            m.score += 1 / (k + rank)
            m.ranks[name] = rank
    return sorted(merged.values(), key=lambda r: (-r.score, r.id))


def search(conn, question: str, strategy: str = "structural", sources: list[str] | None = None,
           k: int = 5, mode: str = DEFAULT_MODE, refs: bool = True,
           vector: np.ndarray | None = None, ft_norm: int = NORMALIZATION) -> list[Result]:
    """`vector`: the question's embedding, if already computed (the evaluation reuses it).
    `ft_norm`: ts_rank_cd normalization flags for the full-text list."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    lists: dict[str, list[Result]] = {}
    if mode in ("hybrid", "vector"):
        if vector is None:
            vector = embed_question(question)
        lists["vector"] = search_vector(conn, vector, strategy, sources, DEPTH)
    if mode in ("hybrid", "fulltext"):
        lists["fulltext"] = search_fulltext(conn, question, strategy, sources, DEPTH, ft_norm)
    ranked = rrf(lists)

    pinned = search_refs(conn, question, strategy, sources, k) if refs else []
    for rank, p in enumerate(pinned, start=1):
        fused = next((r for r in ranked if r.id == p.id), None)
        p.ranks = {"ref": rank, **(fused.ranks if fused else {})}
    pinned_ids = {p.id for p in pinned}
    return (pinned + [r for r in ranked if r.id not in pinned_ids])[:k]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("question")
    p.add_argument("--strategy", default="structural")
    p.add_argument("--sources", nargs="*")
    p.add_argument("-k", type=int, default=5)
    p.add_argument("--mode", default=DEFAULT_MODE, choices=MODES)
    p.add_argument("--no-refs", action="store_true", help="disable the exact-reference shortcut")
    p.add_argument("--explain", action="store_true", help="show each list's rank per result")
    p.add_argument("--full", action="store_true", help="print each chunk's whole text")
    a = p.parse_args()
    with connect() as conn:
        for r in search(conn, a.question, a.strategy, a.sources, a.k, a.mode, not a.no_refs):
            ranks = "  " + " ".join(f"{n}={v}" for n, v in r.ranks.items()) if a.explain else ""
            if a.full:
                print(f"{r.score:.3f}  {r.label()}{ranks}\n{r.content}\n")
            else:
                print(r.line() + ranks)


if __name__ == "__main__":
    main()
