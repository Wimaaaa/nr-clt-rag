# Evaluation questions

`questions.jsonl`: one question per line. `python -m src.eval.run --save eval/results.md`
computes recall@5 and MRR@10 per configuration (method in ADR 0008); `--only ID ...` runs a
subset, `--summary-only` drops the per-question table. The runner stops if an expected ref
has no chunk.

| Field | Meaning |
|---|---|
| `id` | short unique name |
| `question` | as a user would type it (accents optional, colloquial is fine) |
| `expected` | refs that answer it, exactly as in `metadata.refs` (`art. 59`, `art. 59, § 2º`, `12.1.4`, `Anexo VIII:2.7`, `Glossário:Zona Controlada`, `Anexo II` for an annex with no numbered items), at the most specific level that answers; a result counts as a hit if any of its refs is in this list (equality, children do not count) |
| `source` | `CLT`, `NR-10`, `NR-11` or `NR-12` |
| `kind` | `paraphrase` (words differ from the law), `vocabulary` (uses the law's words), `reference` (names a provision) |
| `note` | why the question is interesting, optional |

Take `expected` from the text (`python -m src.retrieval.hybrid_search "..." --full`, or the
PDF/HTML), never from memory: the NR-12 was renumbered in 2019.
