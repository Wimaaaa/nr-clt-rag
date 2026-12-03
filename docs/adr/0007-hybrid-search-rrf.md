# ADR 0007: Hybrid search with RRF, accent-insensitive full-text and exact-reference shortcut

- **Status:** accepted; fusion as the default superseded by [0009](0009-default-search-vector-and-shortcut.md)
  (the shortcut and the full-text config stand)
- **Date:** 2026-12-02

## Context

Vector search finds paraphrases ("vender parte das férias" -> art. 143, which says "converter
1/3 … em abono pecuniário") but is weak on the regulation's exact vocabulary and on
references: the embedding of "o que diz o art. 59-A?" carries almost no meaning. Full-text
search is the opposite. Users also name provisions directly ("art. 482", "item 12.6") and
often type without accents.

## Decision

- **Full-text** over `chunks.tsv` with a text search config `pt_unaccent`: stopwords first
  (`pt_stop`), then `unaccent`, then the Portuguese stemmer (migrations 003 and 004). The
  order matters: the stopword list is accented, so with `unaccent` first "não" became the
  lexeme `nao` and matched 1119 of 2908 chunks. The question goes through `plainto_tsquery` with the
  same config and its lexemes are joined with **OR**; `ts_rank_cd` orders the matches.
- **Fusion by Reciprocal Rank Fusion**, `score = Σ 1 / (60 + rank)`, over the top 20 of each
  list (vector and full-text), with the same strategy and source filters.
- **Exact-reference shortcut:** references in the question are normalized to the format of
  `metadata.refs` (`art. 1º`, `art. 59-A, § 2º`, `12.6.1`, `Anexo VIII:2.7`) and matched by
  equality against that list. The most specific ref is tried first (parágrafo, then article);
  an NR section heading with no chunk of its own (`12.6`) falls back to its children
  (`12.6.%`, with the dot). Matches are **pinned before** the fused list, not fused.
- A letter suffix is read only with the hyphen attached (`59-A`, `§ 1º-A`), as in extraction.
- `--mode vector|fulltext|hybrid` and `--no-refs` exist so the evaluation can compare them.

## Alternatives considered

- **AND between terms** (`websearch_to_tsquery`): "qual o limite de horas extras por dia"
  matched 1 chunk and "posso vender parte das férias" matched 0.
- **Plain `portuguese` config:** "ferias" stems to `fer` and "férias" to `fér`; the unaccented
  question ranked art. 852-H and NR-12 Anexo IV first.
- **Weighted sum of scores:** cosine (~0.3–0.7) and `ts_rank_cd` (unbounded) live on
  different scales that vary per question; calibrating weights needs an evaluation set we do
  not have yet. RRF uses ranks only and has one parameter with a well-known default.
- **Referenced chunks as a third RRF list:** a named provision is explicit intent; fused with
  two lists that may not contain it, it would score ~1/61 and could fall below other results.
- **Prefix match on `ref`:** `ref like 'art. 59%'` returns art. 590–599.
- **BM25 extension (`pg_search`, `pg_textsearch`):** better term weighting, but not available
  on the free Supabase plan; `ts_rank_cd` is enough at about 3000 chunks.

## Consequences

- Each hybrid query costs one embedding call (in the ledger); `--mode fulltext` costs nothing.
- `tsv` and the GIN index were recreated by migration 003; `sql/schema.sql` holds the config.
- `ts_rank_cd` is used without length normalization: long chunks gather more matches. Whether
  that hurts is for the evaluation to show.
- For a question that is only a reference, the results after the pinned chunks are noise;
  the agent's `get_item` tool (phase 7) covers that case.
- An annex reference without a named NR searches every NR source (only NR-12 has annexes
  loaded today).
- Pinned chunks show a score of 1.0; it is a marker, not comparable to RRF scores.
- Negation is lost in full-text ("não" is a stopword): for "ao que não se aplica a NR-12?",
  12.1.4 is 12th in full-text and 3rd after fusion (1st in vector).

## Evidence

Manual checks on 2026-12-02, structural strategy (ranks per list in parentheses):

| Question | First result |
|---|---|
| posso vender parte das ferias | art. 143 (vector 1, full-text 7) |
| qual o limite de horas extras por dia | art. 59 (vector 1, full-text 1) |
| embriaguez habitual é justa causa? | art. 482 (vector 1, full-text 1) |
| botão de parada de emergência precisa ser vermelho? | 12.6.3 (vector 1, full-text 2) |
| o que diz o item 12.6 | 12.6.1, 12.6.1.1, … (shortcut, children) |
| item 2.7 do Anexo VIII | Anexo VIII:2.7 (shortcut) |

Reference parsing cases are in `tests/test_ref_lookup.py`. The quantitative comparison
(recall@5, MRR) is phase 5.
