# ADR 0010: Agent with a retrieve-first graph, two tools and verified citations

- **Status:** accepted
- **Date:** 2026-12-03

## Context

Phase 7 turns retrieval into answers. The answers have to cite the provision they rest on,
the citations have to be checkable, and the agent has to refuse when the indexed text does
not cover the question. The default search (ADR 0009) puts the expected provision in the top
5 for 33 of 37 evaluation questions and in the top 10 for 35. Two known gaps: a question that
only names a reference returns noise after the pinned chunk, and two-hop questions (art. 29
sets the duty; art. 29-A, which cites it, sets the fine) fail with structural chunks.

## Decision

`src/agent/graph.py`, an explicit LangGraph graph:

    START -> retrieve -> model --(tool calls)--> tools -> model ... --(answer)--> finish -> END

- **Model:** `gpt-6-luna` (`CHAT_MODEL`), through the Responses API, with low reasoning
  effort (`AGENT_REASONING_EFFORT`). Price registered in the ledger, with cached input
  (USD 0.10 / 0.50 / 0.01 per million tokens). The graph was built and tuned with
  `gpt-5.4-mini`, which on Chat Completions refuses tools together with reasoning; the
  switch is measured below.
- **retrieve:** the user's literal question goes to `search()` (vector + shortcut, ADR 0009)
  with k = 10 before the model acts. The result reaches the model as a search it has
  already made.
- **Tools:** `SearchPassages` (the same search, k = 5, for the model's own rewrites) and
  `GetItem` (a provision by reference, with fallback to its children). Every passage shows
  its citable labels and a **"Citado por"** line: the provisions whose text mentions it,
  found by regex at query time (`ref_lookup.citing`), labels only.
- **Annex general provisions:** when passages come from an annex with several sections
  (Anexos VI, VII, VIII, X), its first section (general provisions, 430 to 780 tokens) is
  added after the passages, with citable labels (`tools.annex_general`). Anexo X, item 1.3
  exempts from the emergency stop the machines of the annex whose items do not require one;
  a search for "máquina prato rotativo" never brings it. Excluded: single-section annexes
  (no separate general part) and the Anexo XII definitions (about 2,000 tokens, retrieved
  one by one).
- **Citations:** one label per bracket, `[CLT, art. 59, § 2º]`,
  `[NR-12, Anexo XII, item 1, Berço]` (`src/agent/citations.py`). `finish` checks each
  citation against the labels the tools showed in this run. A citation below the indexed
  level (`, alínea f`, `, a)`, `, inciso II`) is valid when its parent was retrieved, and is
  reported as that parent.
- **Refusal:** the prompt asks for a fixed refusal when the passages do not touch the topic,
  and for "the retrieved provisions do not mention it" when they are on topic but lack the
  specific detail asked. An answer with no valid citation is replaced by the refusal in code.
- **At most 6 model calls** per question; the last call has no tools, so the loop always
  ends with an answer. Each call is budget-checked and recorded in the ledger.

## Alternatives considered

- **Let the model make the first search** (plain ReAct): it rewrites the question, and the
  rewrites were never evaluated. "botão de parada de emergência precisa ser vermelho?" puts
  12.6.3 first as written; two rewrites by the model lost it, and the agent refused. It also
  costs one extra model call per question. Measured below: cited 0.95, but by different
  questions, with 2 invalid citations and 2.0 calls.
- **First search with k = 5:** the model rarely searches again once it holds plausible
  passages, so citation stayed at recall@5 (0.89). k = 10 adds about 850 input tokens
  (USD 0.0006) and brings in the answers ranked 6 and 8.
- **Prebuilt `create_react_agent`:** shorter, but it hides where retrieve-first, the step cap,
  the ledger and the citation check plug in.
- **Citation check by prompt only:** "do not cite what you did not read" cannot be verified;
  the label set can. The check found 2 invalid citations in the first run, both alíneas.
- **Forbid alíneas in citations:** worse answers to fit an index limitation; validation
  through the parent keeps the precision and checks what can be checked.
- **A third tool `find_citing`, or a stored reverse-reference table:** the "Citado por" line
  puts the reverse references in front of the model without a call it has to think of, and a
  regex over about 2,000 chunks takes milliseconds, so there is no table to keep in sync.
- **Medium reasoning effort:** did not follow "Citado por" on the two-hop question either
  (0 of 3), at higher cost.
- **Annex general provisions in each chunk's indexed text** (like the hierarchy path): every
  vector of an annex would carry about 600 tokens of the same text, making the annex's
  machines alike to the search, which is the precision ADR 0003 measured. Added at answer
  time instead, where they cost tokens but not ranking.
- **Keep `gpt-5.4-mini`:** the same citation rate at about 6.5 times the cost per call
  (table below). Side by side on 7 questions, it once cited art. 59 for a statement about
  professional drivers that art. 59 does not make; `gpt-6-luna` cited art. 61, § 2º for its
  equivalent statement.

## Consequences

Agent evaluation (`python -m src.eval.agent_run --save eval/agent_results.md`): the 37
retrieval questions plus 5 out-of-scope ones (`eval/out_of_scope.jsonl`). *Retrieved* means
an expected ref was among the passages the agent read. *Cited* means an expected ref is among
the answer's valid citations.

| version | retrieved | cited | invalid citations | out of scope refused | model calls | USD / question |
|---|---|---|---|---|---|---|
| model makes the first search | 0.95 | 0.95 | 2 | 5 / 5 | 2.0 | 0.0028 |
| retrieve-first, k = 5 | 0.89 | 0.89 | 1 | 4 / 5 | 1.0 | 0.0021 |
| retrieve-first, k = 10 | 0.95 | 0.92 | 1 | 5 / 5 | 1.0 | 0.0029 |
| + alínea through parent, "Citado por" in passages | 0.95 | 0.95 | 0 | 5 / 5 | 1.0 | 0.0029 |

The rows above are `gpt-5.4-mini`. Model comparison on the final graph (`agent_run --model`;
cost per model call without cache, since a repeated run is billed mostly at the cached price):

| model | runs: cited | invalid citations | out of scope refused | model calls | USD / call | s / question |
|---|---|---|---|---|---|---|
| `gpt-5.4-mini` | 0.95, 0.95 | 0, 0 | 5/5, 5/5 | 1.0 | 0.0023 | 2.8 |
| **`gpt-6-luna`** | **0.95, 0.97, 0.97** | **0, 0, 0** | **5/5 in all** | **1.1** | **0.00035** | **2.7** |

- `gpt-6-luna` fetched the fine of art. 29-A through "Citado por" in its runs, so its only
  steady miss is `nr12-guards` (retrieval, known since ADR 0008). It uses almost no reasoning
  tokens at low effort (2 per call on average, against 28). One wording slip seen: "pode
  lavrar" (may) where art. 29, § 3º says "acarretará" (shall).
- With `gpt-5.4-mini`, `clt-admission-not-recorded` usually missed: the art. 29 passage shows
  "Citado por: art. 29-A" and art. 47 is retrieved, but the model answered with § 3º (auto de
  infração) and did not fetch the fine.
- The citation check verifies that a label was retrieved, not that the passage supports the
  sentence it ends; that needs reading the answers.
- Annex general provisions, measured with `nr12-rotary-plate-emergency-stop` (kind
  `annex-general`, expects Anexo X, item 1.3). The question came from the user's comparison
  with NotebookLM, which answered it from the whole PDFs. It fails in all 10 retrieval
  configurations, by design, and the agent cites 1.3: agent cited 0.97 on 39 questions
  (`gpt-6-luna`), with about USD 0.0004 and 3.3 s per question against 0.0003 and 2.7 s.
- One run per question: model output varies, so a single question can flip between runs. The
  ladder question cited correctly in 1 of 3 runs before alíneas were validated through their
  parent.
- Each model call has about 2,100 to 3,000 input and 90 to 130 output tokens. Across
  different questions the cache covers little: with about one call per question, only the
  system prompt and tool schemas repeat.
- The reverse references are textual: "art. 29 desta Consolidação" is found, and so is a
  mention in another law's context. Annex items are searched only within their annex.
- The refusal names the indexed sources (read from `sources`), so NR-10 and NR-11 join the
  scope when loaded.
