"""Run a one-off SQL file (e.g. a migration) against DATABASE_URL in one transaction.

Usage: python -m scripts.apply_sql sql/migrations/001_english_names.sql
"""
import sys
from pathlib import Path

import psycopg

from src.config import env


def main(path: str) -> None:
    sql = Path(path).read_text(encoding="utf-8")
    with psycopg.connect(env("DATABASE_URL")) as conn:
        conn.execute(sql)
    print(f"applied {path}")


if __name__ == "__main__":
    main(sys.argv[1])
