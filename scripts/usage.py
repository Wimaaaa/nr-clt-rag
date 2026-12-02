"""Model usage ledger report.

Usage: python -m scripts.usage
"""
import psycopg

from src.config import env


def main() -> None:
    with psycopg.connect(env("DATABASE_URL")) as conn:
        rows = conn.execute(
            """select operation, model, count(*), sum(input_tokens), sum(output_tokens),
                      sum(cost_usd)
               from model_usage group by 1, 2 order by 1, 2""").fetchall()
        total = conn.execute("select coalesce(sum(cost_usd), 0) from model_usage").fetchone()[0]
    print(f"{'operation':22} {'model':24} {'calls':>6} {'input tok':>12} "
          f"{'output tok':>11} {'USD':>10}")
    for op, mod, n, tin, tout, c in rows:
        print(f"{op:22} {mod:24} {n:>6} {tin:>12,} {tout:>11,} {c:>10.6f}")
    print(f"\nTotal: USD {total:.6f} of USD {env('BUDGET_USD', '5')}")


if __name__ == "__main__":
    main()
