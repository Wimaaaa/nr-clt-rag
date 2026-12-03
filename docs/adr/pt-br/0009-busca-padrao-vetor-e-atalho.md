# ADR 0009: Busca padrão é vetor + atalho por referência exata, sem full-text

- **Status:** aceita; substitui a parte de fusão da ADR 0007
- **Data:** 2026-12-03

## Contexto

A ADR 0007 tornou padrão a busca híbrida (vetor + full-text fundidos por RRF k = 60, depois
do atalho por referência exata), na expectativa de que o full-text pegasse o vocabulário
exato da norma e os termos raros. A avaliação da ADR 0008 testou isso em 37 perguntas (13 de
paráfrase, 20 de vocabulário, 4 de referência), sete delas escritas pelo usuário com termos
raros e exatos (CTPS, datilografia, prato rotativo, Rigging, cesto suspenso).

## Decisão

O padrão de `src/retrieval/hybrid_search.py` (`search()` e o CLI) é `mode="vector"` com o
atalho ligado: os chunks citados na pergunta vêm fixados primeiro, depois a lista vetorial.
O full-text e o RRF continuam disponíveis por `--mode hybrid|fulltext`, para comparação. O
atalho (`ref_lookup.py`) não muda.

## Alternativas consideradas

- **Manter o híbrido:** pior em todas as medidas na estratégia estrutural (tabela abaixo). O
  RRF soma 1 / (60 + posição) por lista, então um chunk achado pelas duas listas vence um que
  está em 1º só no vetor (1/65 + 1/63 > 1/61); com OR entre lexemas a lista do full-text é
  quase toda ruído, e essa concordância empurra as respostas certas para baixo.
- **Manter o full-text, descartando termos muito comuns da pergunta** (um corte por
  frequência nos documentos no lugar do IDF): ataca a causa, mas o corte seria ajustado nas
  mesmas 37 perguntas e acrescenta uma estatística do corpus para manter. Vale testar se o
  conjunto de perguntas crescer.
- **Dar peso menor à lista do full-text no RRF (por exemplo 0.5):** mesmo risco de
  sobreajuste; reduz o prejuízo sem um ganho medido que justifique mantê-lo.
- **BM25 (`pg_search`, `pg_textsearch`):** tem IDF, que é o que falhou aqui, mas não está
  disponível no plano gratuito do Supabase (ADR 0007).

## Consequências

Avaliação em 2026-12-03, estratégia estrutural, 37 perguntas (`eval/results.md`):

| modo | recall@5 | MRR@10 | tokens top 5 |
|---|---|---|---|
| vector | 0.81 | 0.73 | 870 |
| fulltext | 0.41 | 0.33 | 1367 |
| hybrid-no-refs | 0.76 | 0.58 | 1164 |
| **vector+refs** | **0.89** | **0.83** | **869** |
| hybrid | 0.86 | 0.68 | 1149 |

- Termos raros e exatos não salvaram o full-text: o `ts_rank_cd` não tem IDF, então em
  "regras de descanso durante a datilografia" a palavra presente em 4 chunks pesa o mesmo que
  "durante", presente em 88, e o art. 72 não aparece no top 10 do full-text. O vetor pôs em
  1º o art. 72, os arts. 14 e 16 (CTPS), os itens do prato rotativo (Anexo X:10) e o Anexo XII:1.
- O full-text ganhou 2 perguntas contra vector+refs nas 30 primeiras (`nr12-ladder-width`
  8 -> 1, `clt-rest-between-shifts` 4 -> 3); essas pioram com este padrão.
- Uma consulta a menos ao banco por busca; o custo por consulta não muda (um embedding).
- Os scores impressos no modo vetorial são scores RRF sobre uma lista só (1 / (60 +
  posição)), não similaridade de cosseno; servem para ordenar, não como limiar de relevância.
- A coluna `chunks.tsv`, seu índice GIN e a configuração `pt_unaccent` ficam: o full-text
  continua em uso na avaliação e pode voltar com IDF ou BM25.
- Com 37 perguntas, uma pergunta vale 0.027; a decisão se apoia sobretudo no MRR (0.83 contra
  0.68), uma diferença de várias perguntas, e não no recall (uma pergunta).
