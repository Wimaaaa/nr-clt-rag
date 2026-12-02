# ADR 0003: Structural chunking by item and article, with a fixed-size baseline

- **Status:** accepted
- **Date:** 2026-12-02

## Context

Answers must cite the regulation's unit: `[NR-12, item 12.6.1]`, `[CLT, art. 59, § 2º]`.
In the NRs the unit is the numbered item (`12.6.1`, `Anexo VIII:1.1`); in the CLT, the
article with its caput, parágrafos, incisos and alíneas. Measured on NR-12 (1014 items,
`cl100k_base` tokenizer): median 62 tokens, p10 32, p99 475, max 1991.

## Decision

Extraction and chunking are separate steps: extraction writes one record per item or
article to `data/interim/`; chunking decides how to merge and split (`src/ingest/chunk.py`).

**Structural strategy:**
- One chunk per item (NR) or article (CLT).
- An item under **30 tokens** merges into its parent item; if the parent is a section title,
  into the previous chunk of the same section. A merge never exceeds **400 tokens**.
- An item over 400 tokens splits by alínea or definition into parts of up to 300 tokens,
  **repeating the caput text** in every part. In the CLT, a long article splits by parágrafo.
- **CLT** (`structural_clt`), measured on 841 articles: median 104 tokens, p90 364, max 1413.
  One chunk per article up to 400 tokens (92% of them). Short articles are **not** merged:
  even the shortest is a full sentence, and merging two articles breaks the chunk's `ref`.
  A longer article splits into parts of up to 300 tokens by parágrafo; every part without
  the caput repeats the caput's **first line** (the whole caput does not fit when it is the
  long one: art. 611-B has a 865-token caput with 30 incisos, cut by inciso, each piece
  repeating "Constituem objeto ilícito ... dos seguintes direitos: [...]"). The path is
  título > capítulo > seção > heading. Annotations ("Redação dada pela Lei nº ...") stay out
  of `indexed_text`, in `metadata.amendments`: repeated in hundreds of articles, they would
  pull both the vector and full-text search towards the amending laws.
- Two text columns: `content` (the citable text, with the item number) and `indexed_text`
  (hierarchical path + content), which is what gets embedded and turned into `tsvector`.
- `metadata.refs` lists every item the chunk covers. In the CLT: the article and each
  provision in the chunk (`["art. 59", "art. 59, § 1º", ...]`), in both strategies, so an
  answer key at article or at parágrafo level works the same way.

**Fixed-size baseline:** windows of 1000 characters with 120 of overlap, cut at a space, over
the **same clean text** (including section titles), with no hierarchical prefix.
`metadata.refs` lists the items the window touches.

## Alternatives considered

- **Fixed size only:** mixes several requirements in one vector and cuts items in half; the
  citation becomes "somewhere between 12.5.17 and 12.6.2".
- **Semantic chunking (split where sentence similarity drops):** ignores the structure the
  regulation already provides and costs extra embeddings.
- **One chunk per item without merging short ones:** items such as "d) servoacionadas;"
  produce meaningless vectors.

## Consequences

- Both strategies share the `chunks` table (`strategy` column) and are evaluated against the
  same answer key through `metadata.refs`. The baseline is favoured: a chunk that touches an
  item counts as a hit even if it cuts the item.
- The baseline differs in two variables (cut boundaries and hierarchical prefix). Separating
  the effect of each requires an ablation, not yet done.
- NR-12: 997 structural chunks (median 105 tokens) and 395 fixed ones (about 280 tokens).
- CLT: 957 structural chunks (median 188 tokens with the path, max 501; 68 articles split)
  and 559 fixed ones (about 285 tokens).

## Evidence

Vector search on 2026-12-02, question "O que a NR-12 diz sobre dispositivos de parada de
emergência?": structural returned 12.6.1.1, 12.6.1, 12.6.2, 12.6.3 and 12.6.5 (similarity
about 0.80); fixed returned windows mixing 3 to 6 items (about 0.73), the first one starting
mid-sentence.

CLT, same day. "Qual o limite de horas extras por dia?": structural put art. 59 first
(0.70); fixed put it third, in a window starting mid-sentence and touching 7 refs.
"O empregado pode vender parte das férias?": structural put art. 143 first ("converter 1/3
... em abono pecuniário", with no word in common with "vender"); fixed put it second.
