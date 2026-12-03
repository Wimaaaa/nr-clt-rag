# ADR 0005: Índice HNSW parcial por estratégia, com varredura iterativa

- **Status:** substituída pela [0013](0013-busca-vetorial-exata.md)
- **Data:** 2026-12-02

## Contexto

A busca vetorial ordena por distância de cosseno. Sem índice, o Postgres compara a pergunta
com todas as linhas (exato, O(n)). Índices aproximados (ANN) trocam um pouco de recall por
velocidade. A busca filtra por estratégia de chunking e, às vezes, por norma. O HNSW do
pgvector aplica o `WHERE` depois de achar os vizinhos: com filtro seletivo, a consulta pode
devolver menos que k linhas.

## Decisão

- **HNSW** com `vector_cosine_ops`, parâmetros padrão (`m = 16`, `ef_construction = 64`).
- **Um índice parcial por estratégia** (`where strategy = 'structural'` e `'fixed'`): o filtro
  de estratégia já está embutido no índice.
- Na consulta: `hnsw.ef_search = 100` e `hnsw.iterative_scan = relaxed_order` (pgvector ≥ 0.8),
  para que o filtro por norma não reduza o número de resultados.
- GIN em `tsv` e B-tree em `(strategy, source, ref)`.

## Alternativas consideradas

- **IVFFlat:** construção rápida e pouca memória, mas precisa de dados para treinar os
  centróides (`lists`) e degrada se os dados mudam. Pior relação entre recall e velocidade.
- **Sem índice (busca exata):** é o que o planejador escolhe nesta escala (ver Evidência).
  Mantemos o índice porque é o desenho que escala, e o custo é pequeno.
- **Um índice só, com filtro pós-busca:** perde resultados quando o filtro é seletivo.
- **Quantização (`halfvec`, binária) ou DiskANN:** fazem sentido em milhões de vetores.

## Consequências

- Com cerca de 1000 linhas por estratégia, o planejador prefere a busca exata; o HNSW passa
  a ser usado conforme o volume cresce.
- A busca exata dá recall de 100% por definição; a avaliação mede a qualidade do chunking e
  do embedding, não do índice.

## Evidência

`EXPLAIN ANALYZE` em 2026-12-02 (NR-12, 997 chunks estruturais): o planejador escolheu
varredura completa + ordenação, 6,5 ms. Com `enable_sort = off` e `enable_seqscan = off`
usou `chunks_emb_structural_hnsw`, 0,7 ms, e devolveu os mesmos 20 resultados da busca exata
(recall@20 = 1,00).
