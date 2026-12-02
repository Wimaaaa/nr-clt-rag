"""Vector search (pgvector, cosine distance).

Usage: python -m src.retrieval.vector_search "question" [--strategy fixed] [--sources NR-12] [-k 5]
"""
import argparse
from dataclasses import dataclass, field

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from src.config import env
from src.index.embeddings import embed


@dataclass
class Result:
    id: int
    source: str
    ref: str | None
    refs: list[str]
    hierarchy: str
    content: str
    score: float
    # Rank of this chunk in each list that found it (filled by hybrid search), e.g.
    # {"vector": 3, "fulltext": 1} or {"ref": 1}.
    ranks: dict[str, int] = field(default_factory=dict)

    def label(self) -> str:
        refs = self.ref or ", ".join(self.refs[:4]) + ("…" if len(self.refs) > 4 else "")
        return f"[{self.source}, {refs}]"

    def line(self) -> str:
        return f"{self.score:.3f}  {self.label()}  {self.content[:110].replace(chr(10), ' ')}"


def connect() -> psycopg.Connection:
    conn = psycopg.connect(env("DATABASE_URL"))
    register_vector(conn)
    return conn


def embed_question(question: str) -> np.ndarray:
    return embed([question], "embedding_query")[0]


def search_vector(conn, vector: np.ndarray, strategy: str = "structural",
                  sources: list[str] | None = None, k: int = 20) -> list[Result]:
    # HNSW returns ef_search neighbours and only then applies the WHERE on source.
    # With iterative_scan (pgvector >= 0.8) the index keeps scanning until it has k rows.
    conn.execute("set hnsw.ef_search = 100")
    conn.execute("set hnsw.iterative_scan = relaxed_order")
    where, params = "", [vector, strategy]
    if sources:
        where, params = "and source = any(%s)", [vector, strategy, sources]
    # The vector is needed twice; the CTE avoids sending it twice.
    rows = conn.execute(
        f"""with q as (select %s::vector as v)
            select id, source, ref, metadata->'refs', hierarchy, content,
                   1 - (embedding <=> q.v) as similarity
            from chunks, q
            where strategy = %s {where}
            order by embedding <=> q.v
            limit {int(k)}""", params).fetchall()
    return [Result(*row) for row in rows]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("question")
    p.add_argument("--strategy", default="structural")
    p.add_argument("--sources", nargs="*")
    p.add_argument("-k", type=int, default=5)
    a = p.parse_args()
    with connect() as conn:
        for r in search_vector(conn, embed_question(a.question), a.strategy, a.sources, a.k):
            print(r.line())


if __name__ == "__main__":
    main()
