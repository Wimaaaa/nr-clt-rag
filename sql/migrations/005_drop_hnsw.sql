-- 005: drop the HNSW indexes; vector search is exact (ADR 0013, 2026-12-04).
-- With 2223 structural rows the planner had started to use the partial HNSW index, which
-- lost the expected chunk from the top 10 for 11 of 236 evaluation questions (4 after a
-- REINDEX). An exact scan takes about 15 ms and is deterministic.
-- Run once: python -m scripts.apply_sql sql/migrations/005_drop_hnsw.sql
drop index if exists chunks_emb_structural_hnsw;
drop index if exists chunks_emb_fixed_hnsw;
