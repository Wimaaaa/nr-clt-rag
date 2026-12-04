# ADR 0013: Busca vetorial exata, sem índice HNSW

- **Status:** aceita; substitui a [0005](0005-indice-vetorial.md)
- **Data:** 2026-12-04

## Contexto

A ADR 0005 criou um índice HNSW parcial por estratégia. Na época, com cerca de 1000 linhas
por estratégia, o planejador preferia a varredura exata, e o índice nunca era usado. Depois
das cargas da NR-10, da NR-11 e da CLT inteira, a estratégia estrutural tem 2223 linhas, e
o planejador passou a usar o índice.

O gabarito externo da fase 9 expôs a mudança. O agente errou quatro perguntas do Anexo I da
NR-11, embora a avaliação da busca pusesse o chunk esperado em 1º lugar. As duas medições se
comportavam de modo diferente:

- **O agente** abre uma conexão e faz uma ou duas buscas, então recebe um plano específico:
  o índice HNSW.
- **A avaliação da busca** faz centenas de buscas na mesma conexão. Depois de cinco
  execuções, o psycopg prepara o comando. O plano genérico não consegue provar que o
  parâmetro `strategy` bate com o predicado do índice parcial, então varre todas as linhas.

Ou seja, a avaliação media a busca exata e o agente usava o índice aproximado. A mesma
pergunta dava um top 10 diferente conforme quantas consultas tinham rodado antes na
conexão. É também a causa provável da variação entre execuções anotada na fase 6.

## Decisão

Remover os dois índices HNSW (`sql/migrations/005_drop_hnsw.sql`). A busca vetorial passa a
ser varredura exata com ordenação. Retirar as configurações de sessão `hnsw.*` de
`search_vector`.

## Alternativas consideradas

- **Manter o HNSW e fazer `REINDEX` depois de cada carga.** Os índices estavam inchados por
  apagar e recarregar várias vezes: 28 MB, que reconstruído ficou com 17 MB. A reconstrução
  reduziu as perdas de 11 para 4 em 236 perguntas, o que ainda deixa o índice aproximado
  perdendo respostas que a busca exata acha. Também é mais um passo para esquecer.
- **`ef_search` ou `m` maiores.** Medido depois (varredura abaixo): com `m = 32`,
  `ef_construction = 128` e `ef_search ≥ 200`, o índice não perde nenhuma pergunta e fica
  cerca de 7 vezes mais rápido que a busca exata (1,8 ms contra 13 ms). Não adotado neste
  tamanho: o ganho é de 11 ms numa resposta de 3 s, e o índice traz parâmetros para manter
  ajustados, reconstrução depois das recargas e um plano que muda entre comandos preparados
  e não preparados. É a configuração de partida quando o corpus crescer.
- **Busca exata com `enable_indexscan = off` por sessão.** Desligaria também o índice GIN do
  full-text e a B-tree do atalho por referência nessa conexão.
- **Desligar comandos preparados** (`prepare_threshold = None`). A avaliação passaria a bater
  com o agente, mas os dois mediriam o índice aproximado.

## Consequências

- Um só plano em todo lugar: a avaliação mede o que o agente recebe, e as execuções são
  determinísticas para os mesmos embeddings.
- A busca leva cerca de 15 ms (estrutural) e 7 ms (fixa) de servidor, contra 1 ms com HNSW.
  É ruído perto de uma resposta de 3,5 s.
- A varredura exata cresce linearmente. Com dezenas de milhares de chunks por estratégia,
  reavaliar um índice aproximado, numa conexão que não prepare comandos, para que o índice
  seja de fato medido.

## Evidência

Medido em 2026-12-04 sobre 236 perguntas: as 181 do gabarito externo mais as 55 curadas.
Chunk esperado no top 10 exato, mas não no top 10 do HNSW:

| Estado do índice | Perguntas perdidas | Sobreposição média do top 10 com o exato |
|---|---|---|
| HNSW como carregado | 11 (clt-05, clt-11, clt-15, nr10-23, nr10-24, nr11-12, nr11-13, nr11-14, nr11-16, nr12-body-30, clt-rest-between-shifts) | 9,55 |
| HNSW depois de `REINDEX` | 4 | 9,78 |
| Sem índice | 0 | 10,00 |

`nr11-14` ("Quantos fueiros…"): o HNSW devolveu só chunks do Anexo VIII da NR-12, enquanto a
busca exata põe o item 2.1.3 do Anexo I da NR-11 em 1º lugar. `EXPLAIN ANALYZE`: HNSW
1,1 ms, exata 15,1 ms.

### Varredura de parâmetros (2026-12-04)

`python -m scripts.bench_hnsw --save eval/hnsw_bench.md`: os 2223 vetores estruturais
copiados para uma tabela de teste, índices recém-construídos (sem predicado parcial, sem
inchaço), comandos preparados desligados, as mesmas 236 perguntas e o tempo de execução no
servidor pelo `EXPLAIN ANALYZE`. Tabela completa e perguntas perdidas em
[`eval/hnsw_bench.md`](../../../eval/hnsw_bench.md).

| índice | ef_search | sobreposição do top 10 | perguntas perdidas | recall@5 | ms (mediana) |
|---|---|---|---|---|---|
| nenhum (exata) | — | 1,000 | 0 | 0,919 | 13,2 |
| m 16, ef_construction 64 (padrão) | 40 (padrão) | 0,946 | 15 | 0,864 | 0,6 |
| m 16, ef_construction 64 | 100 (o que `search_vector` usava) | 0,963 | 8 | 0,886 | 1,0 |
| m 16, ef_construction 64 | 200 | 0,987 | 3 | 0,907 | 1,5 |
| m 16, ef_construction 64 | 400 | 0,996 | 1 | 0,915 | 2,1 |
| m 32, ef_construction 128 | 40 | 0,978 | 3 | 0,907 | 0,8 |
| m 32, ef_construction 128 | 200 | 0,998 | 0 | 0,919 | 1,8 |

- **Com os parâmetros padrão do pgvector, o índice perde 15 de 236 perguntas** e 5,5 pontos
  de recall@5. Com o `ef_search = 100` que o projeto usava, um índice novo perde 8, entre
  as 11 do índice inchado e as 4 depois do `REINDEX`. O índice antigo também era diferente
  (predicado parcial, `iterative_scan`), então a comparação é aproximada, mas o inchaço
  sozinho não explica as perdas. Vetores de 1536 dimensões de
  textos jurídicos parecidos são difíceis para um grafo esparso.
- **Um grafo mais denso ganha de procurar mais num grafo esparso.** `m = 32` com
  `ef_search = 40` empata com `m = 16` com 200 (3 perdidas cada) na metade do tempo. A
  construção dobra (1,1 s para 2,5 s), o que aqui não importa.
- **O recall do índice tem de ser medido no corpus.** Os parâmetros padrão são um ponto de
  partida, não uma garantia: aqui custaram uma pergunta em cada dezesseis.
