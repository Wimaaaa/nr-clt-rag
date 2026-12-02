-- 001: Portuguese identifiers -> English (2026-12-02).
-- The usage ledger is renamed in place so its audit history is preserved; operation and
-- run labels are normalized to the new names. chunks and fontes hold derived data only:
-- they are dropped and rebuilt by the pipeline (sources.json + load).
-- Run once: python -m scripts.apply_sql sql/migrations/001_english_names.sql

alter table if exists uso_modelo rename to model_usage;
do $$
begin
    if exists (select 1 from information_schema.columns
               where table_name = 'model_usage' and column_name = 'criado_em') then
        alter table model_usage rename column criado_em      to created_at;
        alter table model_usage rename column operacao       to operation;
        alter table model_usage rename column modelo         to model;
        alter table model_usage rename column tokens_entrada to input_tokens;
        alter table model_usage rename column tokens_saida   to output_tokens;
        alter table model_usage rename column custo_usd      to cost_usd;
        alter table model_usage rename column execucao       to run_id;
        alter table model_usage rename column detalhes       to details;
    end if;
end $$;
alter index if exists uso_modelo_criado_em rename to model_usage_created_at;

update model_usage set operation = 'embedding_load'  where operation = 'embedding_carga';
update model_usage set operation = 'embedding_query' where operation = 'embedding_consulta';
update model_usage
   set run_id = replace(replace(replace(run_id, 'carga-', 'load-'),
                                '-estrutural', '-structural'), '-fixo', '-fixed')
 where run_id like 'carga-%';

drop table if exists chunks;
drop table if exists fontes;
