# Plan and state

Source of the project's state and the handoff between sessions. Decisions and alternatives
live in the [ADRs](adr/README.md). Update this file at the end of each session: replace the
state, do not append a diary.

**Deadline:** presentable version by the night of 2026-12-04. If time runs short, cut in this
order: UI, NR-10/NR-11, embedding model comparison. Never cut the evaluation.

**Language:** code, schema, comments and this file in English. ADRs in English with a
Portuguese mirror in `docs/adr/pt-br/`. Corpus, refs and citations stay in Portuguese
(`[CLT, art. 59, § 2º]`), and so do domain terms without a good translation (caput, alínea,
inciso).

## Phases

| Phase | Scope | ADRs | State |
|---|---|---|---|
| 1. Foundation | database, schema, hashed download, usage ledger | 0001, 0002, 0006 | done |
| 2. NR-12 | extraction, structural and fixed chunking, load, vector search | 0003, 0004, 0005 | done |
| 3. CLT | extraction, chunking by article, load | 0003, 0004 | done |
| 4. Hybrid search | full-text search, RRF (k = 60), exact-reference shortcut, source filter | 0007 | done |
| 5. Evaluation | `eval/questions.jsonl` (39), recall@5 and MRR@10 in 10 configurations; default search chosen | 0008, 0009 | done |
| 6. NR-10 and NR-11 | extraction with `extract_nr`, load | 0003, 0004 | pending |
| 7. Agent | LangGraph, `search_passages` and `get_item` tools, citations, refusal | 0010 | done |
| 8. Publication | README with diagram, metrics and limitations; public repository | — | pending |

## State on 2026-12-03, end of phase 7

**Verified:**
- Agent (ADR 0010): `python -m src.agent.graph ["pergunta"] [--trace]`. LangGraph graph
  retrieve -> model <-> tools -> finish; `gpt-6-luna` via the Responses API, low reasoning
  effort. First search with the literal question, k = 10; tools `SearchPassages` (k = 5) and
  `GetItem`; each passage lists "Citado por" (reverse references by regex,
  `ref_lookup.citing`). Citations are checked in code against the labels retrieved; an
  alínea/inciso is valid through its parent; an answer with no valid citation becomes the
  refusal.
- Agent evaluation (`python -m src.eval.agent_run --save eval/agent_results.md`, about
  USD 0.02 and 1 minute per run with luna): 39 questions + 5 out of scope
  (`eval/out_of_scope.jsonl`). Retrieved 0.97, cited 0.97, 0 invalid citations, 0 forbidden
  content, 4/5 to 5/5 refusals, 1.2 model calls, USD 0.0004 and 3.3 s per question; only
  steady miss `nr12-guards` (retrieval). An optional `forbid` regex per question marks
  content the answer must not contain.
- Annex general provisions (ADR 0010): when passages come from Anexo VI, VII, VIII or X, the
  annex's first section (general provisions) is appended at answer time
  (`tools.annex_general`). Anexo X, item 1.3 (machines without an emergency-stop requirement
  are exempt) now reaches "prato rotativo" answers. Measured by
  `nr12-rotary-plate-emergency-stop` (kind `annex-general`): misses in every retrieval
  configuration by design, cited by the agent.
- Comparison with NotebookLM (user's test, 2026-12-03, same NR PDFs and the CLT): on "regras
  de segurança para uma máquina prato rotativo" it gave the emergency-stop exemption, which
  our agent missed before the annex fix. On "multa por pagar abaixo do mínimo" (CLT loaded
  from the Planalto link) it cited the right passage, art. 120 in force ("cinquenta e dois
  mil cruzeiros"), but wrote "50 a 2.000 cruzeiros": it read "cinquenta e dois mil" as
  "cinquenta a dois mil". Its source view keeps the four versions of art. 120, struck ones
  marked `~~`. A correct citation with a wrong claim, the same limit our citation check has.
  Material for the README: NotebookLM as a baseline, long context against RAG.
- Default chat model is `gpt-6-luna` (ADR 0010, decided by the user on 2026-12-03): three
  full runs cited 0.95 / 0.97 / 0.97 against 0.95 / 0.95 for `gpt-5.4-mini`, 0 invalid
  citations and 5/5 refusals in all; without cache about USD 0.00035 per model call against
  USD 0.0023; similar latency (about 2.7 s per question). `eval/agent_results.md` is luna;
  the mini run is kept in `eval/agent_results-gpt-5.4-mini.md`. Compare models with
  `python -m src.eval.agent_run --model <name>` (the price must be in `src/ledger.py`).
- `python -m src.agent.graph` with no question opens an interactive prompt.
- NR-12 Anexo XII item 1 split into 38 definitions (`Anexo XII:1:<term>`, section
  "Definições"; bullets kept with their term, a page-wrapped line rejoined, the "Figura 1"
  caption dropped). 1051 items; 1021 structural and 395 fixed chunks loaded. Default search
  unchanged (recall@5 0.89, MRR@10 0.83) with fewer tokens (869 -> 847); fewer long chunks
  also freed full-text slots for CLT questions. `nr12-rigging-plan` now expects the specific
  definition.
- Ledger: `PRICES_PER_MILLION` has cached-input prices; `gpt-6-luna` (0.10 / 0.50 / 0.01)
  and `gpt-5.4-mini` (0.75 / 4.50 / 0.075) registered, both checked by the user on
  2026-12-03. USD 0.61 spent in total, almost all of it on this session's agent runs.
- Evaluation (ADR 0008): `eval/questions.jsonl` has 39 questions (13 paraphrase, 20
  vocabulary, 4 reference, 1 absent, 1 annex-general; 9 from the user), expected refs
  checked against the extracted text. `python -m src.eval.run --save eval/results.md` runs
  10 configurations in about a minute for one embedding call. Structural vector+refs:
  recall@5 0.87, MRR@10 0.82, 831 tokens (the annex-general question misses by design;
  37 questions: 0.89 / 0.83 / 869); hybrid 0.86 / 0.68 / 1149; structural beats fixed on MRR
  and tokens. `ts_rank_cd` normalization 1, 2, 4 tested and rejected (kept 0).
- Default search is vector + exact-reference shortcut (ADR 0009): `DEFAULT_MODE = "vector"`
  in `hybrid_search.py`, used by `search()` and the CLI. `--mode hybrid|fulltext` remain for
  comparison; `search()` accepts a precomputed `vector` and `ft_norm`.
- Supabase: Postgres 17.12, pgvector 0.8.2, unaccent; tables `sources`, `chunks`,
  `model_usage`. Migrations 001 to 004 applied (003: text search config `pt_unaccent`; 004:
  stopwords dropped before `unaccent`; `tsv` and its GIN index recreated each time).
- Hybrid mode (`--mode hybrid`, ADR 0007): full-text with OR between lexemes + vector, top
  20 of each fused by RRF k = 60. In every mode, references named in the question are
  pinned first (`ref_lookup.py`, equality against `metadata.refs`, NR headings fall back to
  children). Manual checks in ADR 0007: art. 143, 59, 482, 12.6.3 first; "item 12.6" and
  "Anexo VIII, item 2.7" resolved by the shortcut. `tests/test_ref_lookup.py` passes.
- `data/sources.json`: NR-10 (2019), NR-11 (2016), NR-12 (Portaria MTE 344/2024), CLT.
  HTML sources are hashed without `<script>` (CLT `e0856c86…`, stable across downloads).
- CLT: 841 articles, 1838 provisions, whole CLT (scope decided: no title filter). 957
  structural chunks (one per article; 68 long articles split by parágrafo repeating the
  caput's first line) and 559 fixed chunks loaded with embeddings.
- Vector search on the CLT: "limite de horas extras" -> art. 59 first; "vender parte das
  férias" -> art. 143 first (structural). Details in ADR 0003.
- Load costs: a full CLT load (both strategies) USD 0.0073, NR-12 USD 0.0049; a retrieval
  evaluation run about USD 0.000007.

**Known limitations of the CLT extraction (accepted):**
- Tables are kept only when they continue a sentence (art. 580 rates); the annexed tables
  after art. 922 (quadro de atividades e profissões) are not indexed.
- The heading "Alimentação" sits before art. 457 in the source with no annotation; kept, not
  verified against the Diário Oficial.
- Fully repealed or vetoed articles are not indexed (ADR 0004): the system cannot answer
  "art. X was repealed".

**Known limitations of the search (accepted, see ADR 0007 to 0009):**
- A question that is only a reference ("o que diz o art. 59-A?") returns the pinned chunk and
  then noise; the agent answers from the pinned chunk.
- `ts_rank_cd` has no length normalization; normalization did not help (ADR 0008).
- `ts_rank_cd` has no IDF: in "regras de descanso durante a datilografia", "datilografia"
  (4 structural chunks) weighs the same as "durante" (88), and full-text misses art. 72 in
  its top 10. Rare exact terms do not rescue full-text on this set.
- Two-hop questions fail with structural chunks: "esquecer de registrar a data de admissão"
  needs art. 29 (the duty) to reach art. 29-A (the fine); fixed chunks hold both and hit at
  rank 4 to 6. The agent sees "Citado por: art. 29-A" on the art. 29 passage; `gpt-6-luna`
  fetches it in its runs, `gpt-5.4-mini` usually did not (ADR 0010).
- The citation check proves a label was retrieved, not that the passage supports the
  sentence; read answers when changing the prompt or the model.
- The agent evaluation is one run per question; model output varies between runs.
- `nr12-guards` ("proteção nas partes que podem machucar" -> 12.5.1) fails in every
  configuration: vector returns items that presuppose guards (12.5.11, Anexo XI). Kept as a
  known miss; the answer key is not adjusted to the search.
- Refs below parágrafo level (inciso, alínea: "art. 482, alínea f") fall back to the article.
- Negation is lost in full-text ("não" is a stopword); vector search still carries it.

- Scores printed in vector mode are RRF scores over one list (1 / (60 + rank)), not cosine;
  no relevance threshold can be read from them.

**Known limitations of the answers (to improve after the deadline; found by the user's
tests on 2026-12-03):**
- Values set outside the corpus are not answered. "qual é o salário mínimo atual": the CLT
  defines the minimum wage (art. 76) and a formula (art. 81) but not its value, which a
  federal law sets every year. The agent says the passages do not give it and cites art. 76.
  That is correct, but not useful. Evaluated by `clt-minimum-wage-value` (kind `absent`, with
  a `forbid` pattern: no value in reais).
- Provisions in the official text that are superseded without express repeal are indexed
  and quoted as written (ADR 0004 indexes the official text in force). "qual a multa por
  pagar abaixo do mínimo?" gets art. 120's "cinquenta e dois mil cruzeiros", with a note that
  the value is in cruzeiros. The same chapter still speaks of a regional minimum ("região,
  zona ou subzona"), unified nationally by the 1988 Constitution. Nothing flags such
  provisions.
- Improvement options to weigh then: a web search tool, or the model's own knowledge, for
  current values. Either way the answer must mark that part as outside the indexed text,
  with its source and date, and keep the citation check for the rest. Flagging superseded
  provisions (a metadata note, or a check for old currencies) would warn the model and the
  reader.
- The out-of-scope metric matches the fixed refusal text. A correct refusal in other words
  ("Não encontrei o art. 1000 entre os dispositivos da CLT...") counts as not refused; this
  happened once with `gpt-6-luna`.

**Next:**
1. Phase 8 (publication) before phase 6: README with diagram (the agent graph and the
   ingestion pipeline), the metrics of ADR 0009 and 0010, limitations (including the
   answer limitations above), the NotebookLM comparison, and an example
   answer; then make the repository public. The deadline's cut order drops NR-10/NR-11 first.
2. Phase 6 if time remains: `extract_nr NR-10 NR-11`, inspect (counts per block, largest
   and smallest items, a definitions list like Anexo XII's), chunk, load. The refusal and
   the agent's source list read from `sources`, so they follow automatically; add a few
   NR-10/NR-11 questions and move `oos-nr10-grounding` into the answer key.
3. More evaluation questions are welcome at any time; rerun and save `eval/results.md`
   and `eval/agent_results.md`.

**Pitfalls already solved (do not reintroduce):**
- `.env` must win over Windows environment variables (`load_dotenv(override=True)`).
- The NR-12 in force was renumbered in 2019: item `12.38` from the original sketch does not
  exist. Take the evaluation's expected refs from the extracted text.
- CLT source quirks handled in `extract_clt.py`: "Art. . 154" and "Art 571." (no dot),
  "Art. 401A." (no hyphen), "TíTULO VI" and "CAPITULO VII" (accents), "SECÇÃO", division
  names in `<h5>` or over two blocks, `<sup>o</sup>`, struck text by `<strike>` and CSS,
  "Vigência encerrada" stamps (marker; heading before it dropped), annotations missing "(" or
  ")", "( VETADO )", a stray `</font>` closing a `<p>` early (art. 29, § 5º: text outside
  blocks is joined to the previous block only if it ended mid-sentence).
- "§ 1º - A empresa" is a parágrafo whose text starts with "A"; "§ 1º-A" is a lettered
  parágrafo. The letter is a suffix only with a hyphen attached, a dot after it, or when the
  base parágrafo already exists in the article.
- In Windows Git Bash, heredocs with non-ASCII characters corrupt text. Edit files with the
  editor tool, not heredoc scripts. Python run from Git Bash needs `C:/...` paths, not `/c/...`.
- `gpt-5.4-mini` refuses tools with reasoning on Chat Completions: keep
  `use_responses_api=True`. Read message text with `.text`, not `.content` (Responses API
  content is a list of blocks).
- The VS Code MSSQL extension flags `sql/*.sql` as T-SQL errors; the files are PostgreSQL.
- `data/interim/` still holds `chunks-nr-12-estrutural.jsonl` and `chunks-nr-12-fixo.jsonl`
  from before the English rename; they are obsolete and can be deleted.

**CLT diagnostic (run after every change to `extract_clt.py`):**

```python
import json, collections, re
A = [json.loads(l) for l in open("data/interim/clt.jsonl", encoding="utf-8")]
duplicated = [(a["ref"], r) for a in A
              for r, n in collections.Counter(p["ref"] for p in a["provisions"]).items() if n > 1]
art_inside = [a["ref"] for a in A
              if any(l.startswith("Art. ") for p in a["provisions"] for l in p["text"].split("\n")[1:])]
ended = [a["ref"] for a in A if any("Vigência encerrada" in p["text"] for p in a["provisions"])]
# lines that do not end a sentence: expect only incisos ending in "; e" / "; ou" and about 7
# provisions whose source lacks the final dot
open_lines = [(p["ref"], l[-60:]) for a in A for p in a["provisions"] for l in p["text"].split("\n")
              if not re.search(r"([.;:!?)\"”]|; e|; ou)$", l)]
print(len(A), duplicated, art_inside, len(ended), len(open_lines))
```

Expected: 841 articles, empty lists, `ended == 0`, `open_lines` about 7.

## Prompt for the next session

```text
Read AGENTS.md and docs/plan.md in C:\WS\nr-clt-rag and do phase 8 (README for publication),
then phase 6 (NR-10 and NR-11) if time remains. Explain the decisions as you go, in
Portuguese; I want to learn chunking and search hands-on.
```
