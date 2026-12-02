"""Full-text search (Postgres tsvector, config pt_unaccent).

Usage: python -m src.retrieval.fulltext_search "question" [--strategy fixed] [--sources NR-12] [-k 5]

The question's lexemes are joined with OR, not AND: a natural-language question has words the
regulation does not use ("posso", "vender"), and requiring all of them matched 0 or 1 chunks
in tests. ts_rank_cd then orders by how many lexemes a chunk covers and how close they are.
"""
import argparse

from src.retrieval.vector_search import Result, connect

CONFIG = "pt_unaccent"  # must match the generated column chunks.tsv (sql/schema.sql)


def search_fulltext(conn, question: str, strategy: str = "structural",
                    sources: list[str] | None = None, k: int = 20) -> list[Result]:
    where, params = "", [question, strategy]
    if sources:
        where, params = "and source = any(%s)", [question, strategy, sources]
    # plainto_tsquery normalizes (unaccent, stopwords, stemming) and joins with '&';
    # swapping to '|' keeps the normalized lexemes. A question made only of stopwords gives
    # an empty tsquery, which matches nothing.
    rows = conn.execute(
        f"""with q as (select replace(plainto_tsquery('{CONFIG}', %s)::text,
                                      ' & ', ' | ')::tsquery as tq)
            select id, source, ref, metadata->'refs', hierarchy, content,
                   ts_rank_cd(tsv, q.tq) as rank
            from chunks, q
            where strategy = %s and tsv @@ q.tq {where}
            order by rank desc, id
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
        for r in search_fulltext(conn, a.question, a.strategy, a.sources, a.k):
            print(r.line())


if __name__ == "__main__":
    main()
