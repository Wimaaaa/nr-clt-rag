-- 004: drop stopwords before removing accents (2026-12-02).
-- In 003, unaccent ran before portuguese_stem, which is where stopwords are dropped; the
-- stopword list is accented, so "não", "já", "até" became lexemes ('nao' matched 1119 of
-- 2908 chunks). pt_stop checks the list first: a stopword is discarded, any other word passes
-- on (accept = false) to unaccent and the stemmer.
-- Run once: python -m scripts.apply_sql sql/migrations/004_stopwords_before_unaccent.sql
create text search dictionary pt_stop (template = simple, stopwords = portuguese, accept = false);
alter text search configuration pt_unaccent
    alter mapping for hword, hword_part, word with pt_stop, public.unaccent, portuguese_stem;

-- tsv is stored: changing the config does not recompute it. Drop and re-add.
drop index if exists chunks_tsv_gin;
alter table chunks drop column if exists tsv;
alter table chunks add column tsv tsvector
    generated always as (to_tsvector('pt_unaccent', indexed_text)) stored;
create index chunks_tsv_gin on chunks using gin (tsv);
