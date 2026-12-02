-- nr-clt-rag schema. Idempotent: safe to re-apply.
create extension if not exists vector;
create extension if not exists unaccent with schema public;

-- Full-text config: stopwords dropped first (the list is accented: "não", "já"), then accent
-- removal, then Portuguese stemming, so "ferias" matches "férias".
do $$ begin
    if not exists (select 1 from pg_ts_dict where dictname = 'pt_stop') then
        create text search dictionary pt_stop
            (template = simple, stopwords = portuguese, accept = false);
    end if;
    if not exists (select 1 from pg_ts_config where cfgname = 'pt_unaccent') then
        create text search configuration pt_unaccent (copy = portuguese);
        alter text search configuration pt_unaccent
            alter mapping for hword, hword_part, word with pt_stop, public.unaccent, portuguese_stem;
    end if;
end $$;

-- One row per downloaded document (an NR or the CLT), with version and hash of the original.
create table if not exists sources (
    id             text primary key,         -- 'NR-10', 'NR-11', 'NR-12', 'CLT'
    title          text not null,
    url            text not null,
    version        text not null,            -- e.g. 'Portaria MTE nº 344/2024'
    valid_until    date,                     -- null = no known end date
    sha256         text not null,
    downloaded_at  timestamptz not null
);

-- A retrievable passage. Both chunking strategies live in the same table so the
-- evaluation compares them with the same search code.
create table if not exists chunks (
    id               bigint generated always as identity primary key,
    strategy         text not null check (strategy in ('structural', 'fixed')),
    source           text not null references sources(id),
    ref              text,                    -- '12.6.1', 'Anexo VIII:1.1', 'art. 59'; null for fixed
    position         int  not null,           -- order in the document (to read neighbours)
    hierarchy        text not null default '',  -- 'NR-12 ... > Dispositivos de parada de emergência > 12.6.1'
    section_title    text,
    content          text not null,           -- the regulation text, as it will be cited
    indexed_text     text not null,           -- hierarchy + content: what gets embedded and tsvector'd
    metadata         jsonb not null default '{}'::jsonb,
    tsv              tsvector generated always as (to_tsvector('pt_unaccent', indexed_text)) stored,
    embedding        vector(1536),
    embedding_model  text,
    unique (strategy, source, position)
);

-- Partial vector indexes, one per strategy: HNSW filters after finding neighbours, so an
-- index that already contains only the right strategy avoids losing results.
create index if not exists chunks_emb_structural_hnsw on chunks
    using hnsw (embedding vector_cosine_ops) where strategy = 'structural';
create index if not exists chunks_emb_fixed_hnsw on chunks
    using hnsw (embedding vector_cosine_ops) where strategy = 'fixed';

create index if not exists chunks_tsv_gin    on chunks using gin (tsv);
create index if not exists chunks_source_ref on chunks (strategy, source, ref);

-- Model usage ledger: one row per API request (or batch), with cost computed from the
-- tokens the API reports. Used for auditing and for the spending cap.
create table if not exists model_usage (
    id             bigint generated always as identity primary key,
    created_at     timestamptz not null default now(),
    operation      text not null,             -- 'embedding_load', 'embedding_query', 'agent_chat', 'eval'
    model          text not null,
    input_tokens   int  not null,
    output_tokens  int  not null default 0,
    cost_usd       numeric(16, 10) not null,  -- one query embedding costs ~USD 0.0000003
    run_id         text,                      -- run identifier (e.g. load-NR-12-structural)
    details        jsonb not null default '{}'::jsonb
);
create index if not exists model_usage_created_at on model_usage (created_at);
