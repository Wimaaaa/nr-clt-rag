-- 002: cost precision (2026-12-02).
-- numeric(12, 6) rounded a single query embedding (~16 tokens = USD 0.00000032) to zero.
-- 10 decimal places keep per-call costs; rows written before this stay rounded.
-- Run once: python -m scripts.apply_sql sql/migrations/002_cost_precision.sql
alter table model_usage alter column cost_usd type numeric(16, 10);
