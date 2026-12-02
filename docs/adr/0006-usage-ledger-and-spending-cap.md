# ADR 0006: Model usage ledger and spending cap

- **Status:** accepted
- **Date:** 2026-12-02

## Context

The project calls paid models (embeddings now; a chat model for the agent and the
evaluation). The budget is personal (USD 5 of credit) and usage must be auditable: how much
each load, each evaluation run and each question cost.

## Decision

- Table `model_usage`: one row per request or batch, with operation, model, input and output
  tokens, cost in USD, run identifier and details.
- Cost computed from the tokens **the API reports** (`usage`), using the price table in
  `src/ledger.py`. A model without a registered price is refused.
- **Cap:** before calling, estimate the cost locally (tiktoken) and refuse if
  `spent so far + estimate > BUDGET_USD`.
- Records use their own autocommit connection: the spend is written even if the operation
  that caused it fails afterwards (the API charges anyway).
- Report: `python -m scripts.usage`.

## Alternatives considered

- **OpenAI usage dashboard only:** does not split by operation or run, and does not stop
  spending before it happens.
- **Local file (CSV/JSONL):** simpler, but lives outside the database that holds everything
  else and does not travel to another machine.
- **Spending limit on the OpenAI project:** complementary; protects the account, does not
  explain usage.

## Consequences

- Prices live in code and must be reviewed when OpenAI changes them.
- The local embedding estimate matched the charge exactly (244,421 tokens for the NR-12 load),
  because the tokenizer is the same. For chat models the output estimate is a ceiling.
- `cost_usd` is `numeric(16, 10)`: with 6 decimal places, a single question embedding (about
  16 tokens, USD 0.00000032) was rounded to zero (migration 002).
- `src/config.py` loads `.env` with `override=True`: an `OPENAI_API_KEY` set in the system
  (from another account) cannot be used by mistake.
