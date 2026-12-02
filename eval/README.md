# Evaluation questions

`questions.jsonl`: one question per line. The runner (phase 5, not written yet) will compute
recall@5 and MRR per configuration.

| Field | Meaning |
|---|---|
| `id` | short unique name |
| `question` | as a user would type it (accents optional, colloquial is fine) |
| `expected` | refs that answer it, exactly as in `metadata.refs` (`art. 59`, `art. 59, § 2º`, `12.1.4`, `Anexo VIII:2.7`); a result counts as a hit if any of its refs is in this list |
| `source` | `CLT` or `NR-12` (later NR-10, NR-11) |
| `kind` | `paraphrase` (words differ from the law), `vocabulary` (uses the law's words), `reference` (names a provision) |
| `note` | why the question is interesting, optional |

Take `expected` from the text (`python -m src.retrieval.hybrid_search "..." --full`, or the
PDF/HTML), never from memory: the NR-12 was renumbered in 2019.
