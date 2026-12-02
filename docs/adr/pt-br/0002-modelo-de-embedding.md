# ADR 0002: Modelo de embedding text-embedding-3-small

- **Status:** aceita
- **Data:** 2026-12-02

## Contexto

O corpus é texto normativo em português (NRs e CLT). As perguntas misturam vocabulário da
norma ("dispositivo de parada de emergência") com paráfrases ("botão vermelho de desligar").
O orçamento é pessoal e limitado (US$ 5 de crédito).

## Decisão

- **`text-embedding-3-small`** da OpenAI, **1536 dimensões**, distância de **cosseno**.
- O modelo fica registrado em cada linha (`chunks.embedding_model`) e na variável
  `EMBEDDING_MODEL`. Trocar de modelo exige recarregar todos os embeddings.
- Todo uso passa pelo ledger ([ADR 0006](0006-ledger-de-uso-e-teto-de-gasto.md)).

## Alternativas consideradas

- **`text-embedding-3-large` (3072 dimensões):** o índice HNSW do pgvector aceita até 2000
  dimensões em `vector`. Exigiria `halfvec` ou o parâmetro `dimensions` para reduzir, com custo
  6,5 vezes maior, sem evidência de ganho neste corpus.
- **Modelo local multilíngue (bge-m3, multilingual-e5) via sentence-transformers:** gratuito,
  mas baixa PyTorch (cerca de 2 GB) e roda em CPU. Fica como comparação opcional, primeiro corte
  se faltar tempo.
- **Reduzir dimensões do 3-small (`dimensions=512`):** os modelos text-embedding-3 aceitam
  truncamento com pouca perda. Desnecessário neste volume (cerca de 6 KB por vetor).

## Consequências

- Custo desprezível: carga da NR-12 nas duas estratégias (244 mil tokens) custou US$ 0,0049.
- Vetores normalizados: cosseno e produto interno dão a mesma ordem. Índice e consulta usam
  `vector_cosine_ops` e `<=>`; operador e classe de operadores precisam coincidir.
- Similaridade de cosseno não é calibrada (0,80 numa pergunta com vocabulário da norma, 0,54
  numa paráfrase). Não usar limiar fixo para decidir "não encontrei".
