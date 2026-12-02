-- 003: accent-insensitive full-text search (2026-12-02).
-- The 'portuguese' config stems "ferias" to 'fer' and "férias" to 'fér': a question typed
-- without accents missed the férias articles entirely. pt_unaccent strips accents before
-- stemming, on both sides (documents here, questions in src/retrieval/fulltext_search.py).
-- Run once: python -m scripts.apply_sql sql/migrations/003_unaccent_fts.sql
create extension if not exists unaccent with schema public;

drop text search configuration if exists pt_unaccent;
create text search configuration pt_unaccent (copy = portuguese);
alter text search configuration pt_unaccent
    alter mapping for hword, hword_part, word with public.unaccent, portuguese_stem;

-- A generated column's expression cannot be altered: drop and re-add (recomputes ~3k rows).
drop index if exists chunks_tsv_gin;
alter table chunks drop column if exists tsv;
alter table chunks add column tsv tsvector
    generated always as (to_tsvector('pt_unaccent', indexed_text)) stored;
create index chunks_tsv_gin on chunks using gin (tsv);
