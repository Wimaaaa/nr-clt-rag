"""Aplica sql/schema.sql no DATABASE_URL e mostra a versão do pgvector.

Uso: python -m scripts.apply_schema
"""
import psycopg

from src.config import ROOT, env


def main() -> None:
    sql = (ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(env("DATABASE_URL")) as conn:
        conn.execute(sql)
        pg = conn.execute("show server_version").fetchone()[0]
        vec = conn.execute(
            "select extversion from pg_extension where extname = 'vector'"
        ).fetchone()[0]
        tabelas = [r[0] for r in conn.execute(
            "select tablename from pg_tables where schemaname = 'public' order by 1"
        )]
    print(f"Postgres {pg} | pgvector {vec} | tabelas: {', '.join(tabelas)}")


if __name__ == "__main__":
    main()
