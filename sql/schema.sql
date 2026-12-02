-- Schema do nr-clt-rag. Idempotente: pode ser reaplicado.
create extension if not exists vector;

-- Uma linha por documento baixado (NR ou CLT), com versão e hash do original.
create table if not exists fontes (
    id            text primary key,          -- 'NR-10', 'NR-11', 'NR-12', 'CLT'
    titulo        text not null,
    url           text not null,
    versao        text not null,             -- ex.: 'Portaria MTE nº 344/2024'
    vigente_ate   date,                      -- null = sem data de fim conhecida
    sha256        text not null,
    baixado_em    timestamptz not null
);

-- Um trecho recuperável. As duas estratégias de chunking convivem na mesma tabela
-- para que a avaliação compare as duas com o mesmo código de busca.
create table if not exists chunks (
    id               bigint generated always as identity primary key,
    estrategia       text not null check (estrategia in ('estrutural', 'fixo')),
    norma            text not null references fontes(id),
    ref              text,                   -- '12.38', 'Anexo VIII:1.1', 'art. 59'; null no fixo
    ordem            int  not null,          -- posição no documento (para ler vizinhos)
    hierarquia       text not null default '',  -- 'NR-12 > Dispositivos de parada de emergência > 12.56'
    titulo_secao     text,
    conteudo         text not null,          -- texto da norma, como será citado
    texto_indexado   text not null,          -- hierarquia + conteudo: o que vira embedding e tsvector
    metadata         jsonb not null default '{}'::jsonb,
    tsv              tsvector generated always as (to_tsvector('portuguese', texto_indexado)) stored,
    embedding        vector(1536),
    embedding_model  text,
    unique (estrategia, norma, ordem)
);

-- Índices vetoriais parciais, um por estratégia: o HNSW filtra depois de achar
-- os vizinhos, então um índice que já contém só a estratégia certa evita perder resultados.
create index if not exists chunks_emb_estrutural_hnsw on chunks
    using hnsw (embedding vector_cosine_ops) where estrategia = 'estrutural';
create index if not exists chunks_emb_fixo_hnsw on chunks
    using hnsw (embedding vector_cosine_ops) where estrategia = 'fixo';

create index if not exists chunks_tsv_gin   on chunks using gin (tsv);
create index if not exists chunks_norma_ref on chunks (estrategia, norma, ref);

-- Ledger de uso de modelos: uma linha por chamada (ou lote) à API, com o custo calculado
-- a partir dos tokens que a própria API devolve. Serve para auditoria e para o teto de gasto.
create table if not exists uso_modelo (
    id              bigint generated always as identity primary key,
    criado_em       timestamptz not null default now(),
    operacao        text not null,           -- 'embedding_carga', 'embedding_consulta', 'chat_agente', 'eval'
    modelo          text not null,
    tokens_entrada  int  not null,
    tokens_saida    int  not null default 0,
    custo_usd       numeric(12, 6) not null,
    execucao        text,                    -- identificador da execução (ex.: carga-NR-12-estrutural)
    detalhes        jsonb not null default '{}'::jsonb
);
create index if not exists uso_modelo_criado_em on uso_modelo (criado_em);
