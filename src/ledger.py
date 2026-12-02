"""Usage ledger for paid models: prices, spending cap and one record per call.

Cost is computed from the tokens the API reports in `usage`. Reconcile with the OpenAI
usage dashboard from time to time; the difference should be rounding only.
"""
from decimal import Decimal

import psycopg
from psycopg.types.json import Jsonb

from src.config import env

# USD per 1 million tokens: (input, output). Checked on 2026-12-02.
# A model without a price here is refused: cost is never left uncomputed.
PRICES_PER_MILLION: dict[str, tuple[Decimal, Decimal]] = {
    "text-embedding-3-small": (Decimal("0.02"), Decimal("0")),
}


class BudgetExceeded(RuntimeError):
    pass


def cost(model: str, input_tokens: int, output_tokens: int = 0) -> Decimal:
    if model not in PRICES_PER_MILLION:
        raise KeyError(f"Register the price of {model} in src/ledger.py before using it")
    price_in, price_out = PRICES_PER_MILLION[model]
    return (price_in * input_tokens + price_out * output_tokens) / Decimal(1_000_000)


def _connect():
    return psycopg.connect(env("DATABASE_URL"), autocommit=True)


def total_spent() -> Decimal:
    with _connect() as conn:
        return conn.execute("select coalesce(sum(cost_usd), 0) from model_usage").fetchone()[0]


def check_budget(estimated_cost: Decimal) -> None:
    budget = Decimal(env("BUDGET_USD", "5"))
    spent = total_spent()
    if spent + estimated_cost > budget:
        raise BudgetExceeded(
            f"Spent USD {spent:.4f} + estimate USD {estimated_cost:.4f} "
            f"exceeds the budget of USD {budget}")


def record(operation: str, model: str, input_tokens: int, output_tokens: int = 0,
           run_id: str | None = None, details: dict | None = None) -> Decimal:
    """Write one ledger row. Uses its own autocommit connection so the spend is recorded
    even if the operation that caused it fails afterwards (the API charges anyway)."""
    value = cost(model, input_tokens, output_tokens)
    with _connect() as conn:
        conn.execute(
            """insert into model_usage
               (operation, model, input_tokens, output_tokens, cost_usd, run_id, details)
               values (%s, %s, %s, %s, %s, %s, %s)""",
            (operation, model, input_tokens, output_tokens, value, run_id,
             Jsonb(details or {})))
    return value
