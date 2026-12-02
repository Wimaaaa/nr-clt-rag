"""Relatório do ledger de uso de modelos.

Uso: python -m scripts.uso
"""
import psycopg

from src.config import env


def main() -> None:
    with psycopg.connect(env("DATABASE_URL")) as conn:
        linhas = conn.execute(
            """select operacao, modelo, count(*), sum(tokens_entrada), sum(tokens_saida),
                      sum(custo_usd), max(criado_em)
               from uso_modelo group by 1, 2 order by 1, 2""").fetchall()
        total = conn.execute("select coalesce(sum(custo_usd), 0) from uso_modelo").fetchone()[0]
    print(f"{'operação':22} {'modelo':24} {'chamadas':>8} {'tok.entrada':>12} "
          f"{'tok.saída':>10} {'US$':>10}")
    for op, mod, n, te, ts, c, _ in linhas:
        print(f"{op:22} {mod:24} {n:>8} {te:>12,} {ts:>10,} {c:>10.6f}")
    print(f"\nTotal: US$ {total:.6f} de US$ {env('ORCAMENTO_USD', '5')}")


if __name__ == "__main__":
    main()
