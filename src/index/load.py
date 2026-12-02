"""Embed the chunks and load them into Postgres (replaces the previous load of the source).

Usage: python -m src.index.load NR-12 [--strategies structural fixed]

Embeddings are computed before the database transaction: if the API fails, the previous
data stays intact, and whatever was spent is already in the ledger.
"""
import argparse
import json

import psycopg
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from src import ledger
from src.config import DATA_INTERIM, env
from src.index.embeddings import count_tokens, embed, model
from src.ingest.download import get_source


def _upsert_source(conn, source_id: str) -> None:
    s = get_source(source_id)
    conn.execute(
        """insert into sources (id, title, url, version, valid_until, sha256, downloaded_at)
           values (%s, %s, %s, %s, %s, %s, %s)
           on conflict (id) do update set title = excluded.title, url = excluded.url,
             version = excluded.version, valid_until = excluded.valid_until,
             sha256 = excluded.sha256, downloaded_at = excluded.downloaded_at""",
        (s["id"], s["title"], s["url"], s["version"], s["valid_until"], s["sha256"],
         s["downloaded_at"]))


def load(source_id: str, strategy: str) -> None:
    path = DATA_INTERIM / f"chunks-{source_id.lower()}-{strategy}.jsonl"
    chunks = [json.loads(line) for line in path.open(encoding="utf-8")]
    texts = [c["indexed_text"] for c in chunks]
    tokens = sum(count_tokens(t) for t in texts)
    print(f"{source_id}/{strategy}: {len(chunks)} chunks, {tokens:,} tokens, "
          f"estimate USD {ledger.cost(model(), tokens):.4f}")

    vectors = embed(texts, "embedding_load", run_id=f"load-{source_id}-{strategy}")

    with psycopg.connect(env("DATABASE_URL")) as conn:
        register_vector(conn)
        _upsert_source(conn, source_id)
        conn.execute("delete from chunks where source = %s and strategy = %s",
                     (source_id, strategy))
        with conn.cursor() as cur:
            cur.executemany(
                """insert into chunks (strategy, source, ref, position, hierarchy, section_title,
                       content, indexed_text, metadata, embedding, embedding_model)
                   values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                [(c["strategy"], c["source"], c["ref"], c["position"], c["hierarchy"],
                  c["section_title"], c["content"], c["indexed_text"], Jsonb(c["metadata"]),
                  v, model()) for c, v in zip(chunks, vectors)])
    print(f"  loaded. Total spent in ledger: USD {ledger.total_spent():.4f}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("sources", nargs="+")
    p.add_argument("--strategies", nargs="+", default=["structural", "fixed"])
    args = p.parse_args()
    for source_id in args.sources:
        for strategy in args.strategies:
            load(source_id, strategy)


if __name__ == "__main__":
    main()
