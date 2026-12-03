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
- **`ef_search` ou `m` maiores.** Troca velocidade por recall sem chegar ao exato, e exige
  uma varredura de parâmetros sem ganho neste tamanho.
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
