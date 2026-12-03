# ADR 0009: Default search is vector + exact-reference shortcut, without full-text

- **Status:** accepted; supersedes the fusion part of ADR 0007
- **Date:** 2026-12-03

## Context

ADR 0007 made hybrid search (vector + full-text fused by RRF k = 60, after the
exact-reference shortcut) the default, on the expectation that full-text would catch the
regulation's exact vocabulary and rare terms. The evaluation of ADR 0008 tested that on 37
questions (13 paraphrase, 20 vocabulary, 4 reference), seven of them written by the user with
rare exact terms (CTPS, datilografia, prato rotativo, Rigging, cesto suspenso).

## Decision

The default of `src/retrieval/hybrid_search.py` (`search()` and the CLI) is `mode="vector"`
with the shortcut on: chunks named in the question are pinned first, then the vector list.
Full-text and RRF stay available through `--mode hybrid|fulltext` for comparison. The
shortcut (`ref_lookup.py`) is unchanged.

## Alternatives considered

- **Keep hybrid:** lower on every measure on the structural strategy (table below). RRF adds
  1 / (60 + rank) per list, so a chunk found by both lists beats one first in vector alone
  (1/65 + 1/63 > 1/61); with OR between lexemes the full-text list is mostly noise, and that
  agreement pushes right answers down.
- **Keep full-text, drop very common query terms** (a document-frequency cutoff standing in
  for IDF): addresses the cause, but the cutoff would be tuned on the same 37 questions, and
  it adds a corpus statistic to maintain. Worth testing if the question set grows.
- **Weight the full-text list lower in RRF (e.g. 0.5):** same overfitting risk; it shrinks
  the harm without a measured gain to keep.
- **BM25 (`pg_search`, `pg_textsearch`):** has IDF, which is what failed here, but is not
  available on the free Supabase plan (ADR 0007).

## Consequences

Evaluation on 2026-12-03, structural strategy, 37 questions (`eval/results.md`):

| mode | recall@5 | MRR@10 | tokens top 5 |
|---|---|---|---|
| vector | 0.81 | 0.73 | 870 |
| fulltext | 0.41 | 0.33 | 1367 |
| hybrid-no-refs | 0.76 | 0.58 | 1164 |
| **vector+refs** | **0.89** | **0.83** | **869** |
| hybrid | 0.86 | 0.68 | 1149 |

- Rare exact terms did not rescue full-text: `ts_rank_cd` has no IDF, so in "regras de
  descanso durante a datilografia" the word in 4 chunks weighs the same as "durante" in 88,
  and art. 72 is not in full-text's top 10. Vector put art. 72, art. 14 and art. 16 (CTPS),
  the prato rotativo items (Anexo X:10) and Anexo XII:1 first.
- Full-text won 2 questions against vector+refs on the first 30 (`nr12-ladder-width` 8 -> 1,
  `clt-rest-between-shifts` 4 -> 3); those regress with this default.
- One fewer database query per search; the cost per query is unchanged (one embedding).
- Scores printed in vector mode are RRF scores over one list (1 / (60 + rank)), not cosine
  similarity; they order results but carry no relevance threshold.
- The `chunks.tsv` column, its GIN index and the `pt_unaccent` config stay: full-text is
  still used by the evaluation and may come back with IDF or BM25.
- 37 questions put one question at 0.027; the decision rests mainly on MRR (0.83 against
  0.68), a gap of several questions, not on recall (one question).
