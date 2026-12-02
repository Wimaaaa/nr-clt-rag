# ADR 0008: Retrieval evaluation by expected refs, recall@5 and MRR@10

- **Status:** accepted
- **Date:** 2026-12-02

## Context

Phases 2 to 4 chose chunking and search strategies from a handful of manual checks (ADR 0003,
ADR 0007). Each choice left an open question that only a fixed question set can settle:
structural against fixed chunks, hybrid against vector, the shortcut's share of the gain, and
`ts_rank_cd` normalization. The evaluation has to be cheap enough to rerun after every change
and must not need an LLM judge.

## Decision

- **Question set:** `eval/questions.jsonl`, 30 questions over CLT and NR-12, labelled
  `paraphrase` (11), `vocabulary` (15) or `reference` (4). Expected refs were taken from the
  extracted text, each at the most specific level that answers (`art. 477, § 6º`, not
  `art. 477`). Several expected refs are alternatives: any one answers.
- **Hit:** a result is a hit when any of its `metadata.refs` equals an expected ref. Equality
  only; children do not count (`12.16.3.1` is not a hit for `12.16.3`).
- **Metrics:** recall@5 (share of questions with a hit in the top 5, the size of an answer
  prompt) and MRR@10 (mean of 1 / rank of the first hit, 0 below rank 10). Also the mean
  tokens of the top 5, because a fixed chunk lists about 5 refs against 1 to 2 for a
  structural one and gets more chances to hit.
- **Configurations:** {structural, fixed} x {vector, fulltext, hybrid-no-refs, vector+refs,
  hybrid}, so RRF's effect and the shortcut's are measured apart.
- **No source filter:** a user does not say which regulation to search.
- **Checks before running:** every expected ref must exist in a chunk of each strategy, or the
  runner stops; a question that cannot be answered hides an error in the answer key.
- **Cost:** question embeddings are computed once per run in one ledger call
  (`embedding_eval`) and reused by every configuration.

## Alternatives considered

- **LLM judge of relevance:** catches answers outside the expected refs, but costs per run,
  varies between runs, and grades the retrieval with a model as uncertain as the one it
  feeds. Kept for the answer evaluation of phase 7, if at all.
- **Counting children of an expected ref as hits:** makes "12.6"-style answers easier to
  write, but a sub-item about small businesses would then count as an answer about all
  employers.
- **recall over all expected refs:** the expected refs are alternatives, not a set that must
  all be retrieved; requiring all would punish a correct single answer.
- **Fixing the answer key when a question fails everywhere** (`nr12-guards`): rejected; the
  key states what answers the question, not what the search returns.

## Consequences

Results on 2026-12-02 (`eval/results.md`, normalization 0):

| strategy | mode | recall@5 | MRR@10 | tokens top 5 |
|---|---|---|---|---|
| structural | vector | 0.80 | 0.72 | 863 |
| structural | fulltext | 0.40 | 0.32 | 1379 |
| structural | hybrid-no-refs | 0.73 | 0.57 | 1216 |
| structural | vector+refs | **0.90** | **0.84** | 862 |
| structural | hybrid | 0.87 | 0.70 | 1196 |
| fixed | vector | 0.80 | 0.64 | 1441 |
| fixed | vector+refs | 0.90 | 0.76 | 1428 |
| fixed | hybrid | 0.80 | 0.66 | 1447 |

- **Structural over fixed** (ADR 0003 confirmed): same recall, higher MRR, about 40% fewer
  tokens.
- **The shortcut carries the hybrid's gain:** reference recall goes from 0.00–0.25 to 1.00.
- **RRF with this full-text hurts rank:** a chunk first in vector alone scores 1/61, below one
  fifth in vector and third in full-text (1/65 + 1/63). With OR between lexemes, common words
  ("máquina", "trabalho") match much of the corpus, so the full-text list is mostly noise
  and its "agreement" pushes the right chunk down. Full-text won 2 questions and lost 8
  against vector+refs.
- **`ts_rank_cd` normalization does not help:** 1 and 4 change one question either way;
  2 (divide by length) drops structural hybrid recall to 0.73 by favouring tiny chunks.
  Kept at 0. Flag 32 only rescales and was not tested.
- **Not decided here:** switching the default from hybrid to vector+refs. The set has no
  rare exact-term questions (standard codes, specific machine names), where full-text should
  win; 30 questions put one question at 0.033. The decision waits for those questions.
- Self-written questions by the same author as the system are a bias; the user's own
  questions are to be added.
