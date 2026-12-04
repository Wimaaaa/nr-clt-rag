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
| 6. NR-10 and NR-11 | extraction with `extract_nr`, load, 16 evaluation questions | 0003, 0004, 0011 | done |
| 7. Agent | LangGraph, `search_passages` and `get_item` tools, citations, refusal | 0010 | done |
| 8. Publication | README with diagram, metrics and limitations; public repository | — | README done; repository still private |
| 9. Extraction audit and external answer key | audit every extracted item against its source; external question set checked by literal quotes | 0004, 0008, 0011, 0012, 0013 | done |

## Phase 9: extraction audit and external answer key

**Why:** every extraction bug before this phase was found by accident (the NotebookLM test,
the NR-12 diff). Extraction errors do not raise; they show up as worse answers.

**Part A (done, ADR 0012).**
- `python -m scripts.audit_extraction [NR-12 ...] [--save eval/audit.md] [--interim DIR]`,
  no model: coverage by word 5-grams against the raw text (`src/ingest/source_text.py`),
  known noise classified and counted, then numbering, shape and the annex map. Today:
  coverage NR-10 97.27%, NR-11 99.61%, NR-12 99.74%, CLT 99.73%, no suspect listed. On the
  extraction before the fixes it lists every error fixed in 75b1c6a and 0c78f57.
- Fixed from the audit: NR-12 Anexo I parts A) and B) (refs `Anexo I:A.1.3`, part B used to
  be swallowed by 1.4); quadros read from PyMuPDF `find_tables` cells, one self-describing
  line per row (Anexo I QUADRO I in A.1.3; `Anexo XI:Quadro I` and `Quadro II` as items,
  they were part of item 17); the Anexo XII form is one item (its fields were items 9, 13,
  14, 16); short subtitles ending in a period (Anexo IX 1.2.x, VIII 3.3) and a subtitle's
  section ending at the next item outside it; a page starting with a cited number (Anexo
  VIII 2.6.4); NR-10 table header on its own line. CLT: provisions that say only
  "Revogado." (art. 432 § 2º, art. 433 parágrafo único) dropped; stray comma in art. 525.
  Citations accept "Anexo I, item A.1.3".
- NR-10 has no Anexo I in the PDF and nothing refers to one: the glossary sits where it
  would be. Not an error.
- `python -m tests.test_extraction_nr [--update]`, no database: raw hashes against
  `data/sources.json`, a snapshot per source (`tests/snapshots/*.tsv`: ref, text hash,
  section hash) shown as a diff, fixed cases for the bugs of phases 6 and 9.
- Reloaded NR-10, NR-12 and the CLT; both evaluations rerun (figures in the state below).

**Part B (done; ADR 0013 came out of it).**
- The user's batches in `eval/external/*.jsonl`, written by ChatGPT from `data/raw/` with
  `eval/external/PROMPT.md`: 197 objects, 181 in scope, 15 out of scope, 1 note. Quote
  check: all 181 found under the location the writer named (178 in order, 3 NR-10 table
  quotes in any order); no extraction loss, nothing invented, no bad question.
- First run: 168 correct, 5 partial, 5 wrong, 3 refused; 4 of the wrong ones on NR-11
  Anexo I, with the expected chunk ranked first by the retrieval evaluation but never seen
  by the agent. Cause: the planner had started using the partial HNSW index (2223
  structural rows). The agent got it; the evaluation, after five executions per
  connection, got psycopg's prepared statement, whose generic plan cannot use a partial
  index, so it scanned every row: exact. HNSW lost the expected chunk from the top 10 for
  11 of 236 questions (4 after `REINDEX`; the index had bloated from 17 to 28 MB over
  reloads). Fixed by dropping the HNSW indexes (ADR 0013, migration 005): exact search,
  about 15 ms, deterministic.
- Run after the fix (`eval/external_results.md`): recall@5 0.96, retrieved 0.99, cited 0.98,
  2 invalid citations; judge 171 correct, 8 partial, 0 wrong, 2 refused (`nr12-annex-a-10`,
  "letras B e E" of Anexo III, and `nr12-annex-b-08`, Anexo VIII 2.1.3: retrieval). Partial
  answers omit a condition or exception of the provision. Out of scope 12/15: `oos-10` and
  `oos-15` refuse in other words; `oos-13` (OSHA lockout rule) answered 29 CFR 1910.147
  from the model's own knowledge, said so, and cited NR-12 12.11.3, passing the citation
  check. About USD 0.04 per run (agent 0.03, judge 0.01), 6 minutes.
- Retrieval on the external key, 10 configurations (`python -m src.eval.run --questions
  eval/external_questions.jsonl --save eval/external_retrieval.md`): structural vector+refs
  0.96 / 0.87 / 644 tokens; vector alone 0.95 / 0.86; hybrid 0.88 / 0.68; fixed vector+refs
  0.85 / 0.72 / 1424. Structural beats fixed on recall here (they tie on the curated key).

Code:
- `python -m src.eval.external check` (no model): every quote matched against the items, in
  order, at least 85% of its words; classes found / found-elsewhere / not-found, the last
  split by a raw-text search into extraction loss, revoked and invented. Table quotes in the
  PDF's column layout match with words in any order. Writes
  `eval/external_questions.jsonl`, `eval/external_out_of_scope.jsonl` and
  `eval/external_check.md`.
- `python -m src.eval.external run`: check, then the agent, the default search's rank and an
  LLM judge (`gpt-6-luna`, through the ledger: correct / partial / wrong / refused), causes
  (retrieval or answer), report `eval/external_results.md` by source, block, kind and focus,
  with the bad questions listed. Tested end to end on `tests/external_sample/sample.jsonl`
  (6 objects: an invented quote, a wrong location, an out-of-scope question) for about
  USD 0.003 per run. `src.eval.run` and `src.eval.agent_run` take `--questions` (and
  `--out-of-scope`).

**Budget:** under USD 0.30 for the phase; spent about USD 0.21 (reloads, evaluation runs,
two external runs). Ledger total about USD 0.89.

## State on 2026-12-04, end of phase 9

**Verified:**
- HNSW parameter sweep (`scripts/bench_hnsw.py`, `eval/hnsw_bench.md`, ADR 0013 evidence):
  scratch table, prepared statements off, 236 questions. Defaults (m 16, ef_search 40) lose
  15 questions, recall@5 0.864; m 32 / ef_construction 128 / ef_search 200 loses none,
  1.8 ms against 13 ms exact. Decision unchanged: exact search at this size. About
  USD 0.0001 (question embeddings); the scratch table is dropped after the run.
- README for publication (`README.md`): three real answers (férias, prato rotativo, zona de
  risco 13,8 kV), retrieval and agent tables, ingestion and agent diagrams (Mermaid),
  limitations, the NotebookLM comparison, how to run. Git history checked for secrets before
  publishing: no `.env`, keys or raw sources were ever committed. Making the repository
  public is left to the user (no `gh` here; outward-facing). No LICENSE file yet.
- NR-10 and NR-11 loaded (ADR 0011). One extractor for the three PDFs: a number starts an
  item only if it can follow the previous one (`_follows`); titles and subtitles need their
  first child next; revoked items with printed text are dropped (10.13.1, 10.14.1, 10.14.5,
  11.2.6); page numbers only at a page edge and close to the page's own number; sentences
  cut by a page break rejoined; body glossary as block `Glossário` (`Glossário:<term>`);
  unnumbered annex as `Anexo II`; NR-10 Anexo III one item per course (`WHOLE_SECTIONS`);
  NR-10 table of radii rebuilt as self-describing rows (`_table_rows`); upper-case titles
  and terms in sentence case. NR-10: 130 items, 125 structural / 43 fixed chunks. NR-11:
  127 items, 113 / 34.
- NR-12 re-extracted with the same extractor and diffed against the previous output after
  every change: only improvements (≤ signs in Anexo I QUADRO I, stray page number gone,
  28 page-cut items rejoined, legends one entry per line, Anexo XII titles in sentence case,
  and the Anexo XII definitions cesta aérea / cesto acoplado / cesto suspenso, silently
  dropped before, now indexed). Since phase 9 (ADR 0012): 1042 items, 1028 structural /
  400 fixed chunks. Reloaded.
- Upper case hurts embeddings: "o que é um cesto suspenso?" scored 0.531 cosine against
  "CESTO SUSPENSO: ..." and 0.598 against "Cesto suspenso: ..."; rank 13 -> 1.
- `citations.to_ref` maps "Glossário, <term>" back to its ref (for `GetItem`);
  `tests/test_citations.py` covers the new label forms.
- Evaluation: 55 questions (16 new on NR-10/NR-11: tables, glossary, curricula, revoked-free
  text, references to an annex without items). Default search recall@5 0.91, MRR@10 0.83,
  764 tokens; the 39 earlier questions unchanged at 0.87 / 0.82. Agent: retrieved 0.98,
  cited 0.98, 1 invalid citation (`clt-overtime-limit`, one run), 1.1 calls, USD 0.0004 and
  2.9 s per question; out of scope 5/5 (run after ADR 0013). Retrieval figures unchanged by
  ADR 0013: the evaluation was already measuring exact search.
  `oos-nr10-grounding` moved into the answer key as `nr10-grounding`; new out-of-scope
  question `oos-nr35-height`.
- Run-to-run variation: the first retrieval evaluation right after a reload gave 0.85 / 0.81
  on the 39 earlier questions; four later runs gave 0.87 / 0.82, with top-5 tokens moving
  834 to 840. Likely cause: the HNSW index used by the first queries on a connection
  (ADR 0013). Vector search is exact and deterministic now; the agent still varies.
- Agent (ADR 0010): `python -m src.agent.graph ["pergunta"] [--trace]`. LangGraph graph
  retrieve -> model <-> tools -> finish; `gpt-6-luna` via the Responses API, low reasoning
  effort. First search with the literal question, k = 10; tools `SearchPassages` (k = 5) and
  `GetItem`; each passage lists "Citado por" (reverse references by regex,
  `ref_lookup.citing`). Citations are checked in code against the labels retrieved; an
  alínea/inciso is valid through its parent; an answer with no valid citation becomes the
  refusal.
- Agent evaluation (`python -m src.eval.agent_run --save eval/agent_results.md`, about
  USD 0.025 and 1 minute per run with luna): 55 questions + 5 out of scope
  (`eval/out_of_scope.jsonl`); figures in the phase 6 bullet above. Only steady miss
  `nr12-guards` (retrieval). An optional `forbid` regex per question marks content the
  answer must not contain.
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
  Written up in the README ("Comparison with NotebookLM").
- Default chat model is `gpt-6-luna` (ADR 0010, decided by the user on 2026-12-03): three
  full runs cited 0.95 / 0.97 / 0.97 against 0.95 / 0.95 for `gpt-5.4-mini`, 0 invalid
  citations and 5/5 refusals in all; without cache about USD 0.00035 per model call against
  USD 0.0023; similar latency (about 2.7 s per question). `eval/agent_results.md` is luna;
  the mini run is kept in `eval/agent_results-gpt-5.4-mini.md`. Compare models with
  `python -m src.eval.agent_run --model <name>` (the price must be in `src/ledger.py`).
- `python -m src.agent.graph` with no question opens an interactive prompt.
- NR-12 Anexo XII item 1 split into 38 definitions (`Anexo XII:1:<term>`, section
  "Definições"; bullets kept with their term, a page-wrapped line rejoined, the "Figura 1"
  caption dropped). Item and chunk counts in the phase 6 bullet above. `nr12-rigging-plan`
  expects the specific definition.
- Ledger: `PRICES_PER_MILLION` has cached-input prices; `gpt-6-luna` (0.10 / 0.50 / 0.01)
  and `gpt-5.4-mini` (0.75 / 4.50 / 0.075) registered, both checked by the user on
  2026-12-03. About USD 0.74 spent in total, almost all of it on agent evaluation runs.
- Evaluation (ADR 0008): `eval/questions.jsonl` has 55 questions (19 paraphrase, 28
  vocabulary, 6 reference, 1 absent, 1 annex-general; 23 CLT, 16 NR-12, 10 NR-10, 6 NR-11;
  9 from the user, none on NR-10/NR-11), expected refs checked against the extracted text.
  `python -m src.eval.run --save eval/results.md` runs 10 configurations in about a minute
  for one embedding call. After the phase 9 reload: structural vector+refs recall@5 0.91,
  MRR@10 0.83 (no question changed rank); hybrid 0.89 / 0.72 / 1040 tokens; structural beats
  fixed on MRR (0.74, was 0.77: windows after the changed text shifted) and tokens (1437).
  `ts_rank_cd` normalization 1, 2, 4 tested and rejected (kept 0).
- Default search is vector + exact-reference shortcut (ADR 0009): `DEFAULT_MODE = "vector"`
  in `hybrid_search.py`, used by `search()` and the CLI. `--mode hybrid|fulltext` remain for
  comparison; `search()` accepts a precomputed `vector` and `ft_norm`.
- Supabase: Postgres 17.12, pgvector 0.8.2, unaccent; tables `sources`, `chunks`,
  `model_usage`. Migrations 001 to 005 applied (005: HNSW indexes dropped, ADR 0013) (003: text search config `pt_unaccent`; 004:
  stopwords dropped before `unaccent`; `tsv` and its GIN index recreated each time).
- Hybrid mode (`--mode hybrid`, ADR 0007): full-text with OR between lexemes + vector, top
  20 of each fused by RRF k = 60. In every mode, references named in the question are
  pinned first (`ref_lookup.py`, equality against `metadata.refs`, NR headings fall back to
  children). Manual checks in ADR 0007: art. 143, 59, 482, 12.6.3 first; "item 12.6" and
  "Anexo VIII, item 2.7" resolved by the shortcut. `tests/test_ref_lookup.py` passes.
- `data/sources.json`: NR-10 (2019), NR-11 (2016), NR-12 (Portaria MTE 344/2024), CLT.
  HTML sources are hashed without `<script>` (CLT `e0856c86…`, stable across downloads).
- CLT: 841 articles, 1836 provisions, whole CLT (scope decided: no title filter). 957
  structural chunks (one per article; 68 long articles split by parágrafo repeating the
  caput's first line) and 559 fixed chunks loaded with embeddings.
- Vector search on the CLT: "limite de horas extras" -> art. 59 first; "vender parte das
  férias" -> art. 143 first (structural). Details in ADR 0003.
- Load costs: a full CLT load (both strategies) USD 0.0073, NR-12 USD 0.0049; a retrieval
  evaluation run about USD 0.000007.

**Known limitations of the CLT extraction (accepted):**
- `data/raw/clt.htm` was found corrupted on 2026-12-03 (56,886 replacement characters, hash
  different from `data/sources.json`, modified after the download); downloaded again, the
  hash matched and the extraction was identical. `tests.test_extraction_nr` now checks raw
  hashes first.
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
1. Finish phase 8 (user): read the README as rendered on GitHub (Mermaid diagrams), choose a
   license, push (`main` is many commits ahead of `origin`), make the repository public.
2. Answers that mix the model's own knowledge with a valid citation (`oos-13`): tell the
   prompt to refuse anything the passages do not say, or have the judge-style check run on
   answers, not only on citations. Partial answers (8 in the external run) mostly omit a
   condition or an exception; read them before changing the prompt.
3. `data/sources.json` gives NR-10 `valid_until` 2027-05-31: find the text that replaces it
   and plan its load before that date.
4. Out-of-scope metric: count a refusal in other words (for example, no valid citation and
   no claim) instead of matching the fixed text.
5. Answer limitations above (values outside the corpus, superseded provisions) after the
   deadline.
6. Accepted extraction leftovers (ADR 0012): each quadro row repeats the quadro title; the
   Anexo XII form item is crude text; "Colhedoras ... entre outras.;" in Anexo XI Quadro I
   keeps the source's punctuation.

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
- `extract_nr.py` rules written for one PDF broke another three times in phase 6 (bare
  numbers dropped from an NR-12 table, a length-only title rule, a short-line subtitle rule
  that swallowed page-broken NR-12 items). After every change run
  `python -m tests.test_extraction_nr` and read the snapshot diff, then the audit.
- Python text-mode writes on Windows use CRLF: write reports and snapshots with
  `newline="\n"`.
- Quadros are read from `find_tables` only under a "QUADRO <roman> -" heading or on the page
  after one that ended inside a table; a quadro that the previous item does not mention is
  its own item. A new PDF with tables drawn differently needs the audit's flattened-table
  check.
- Do not add an approximate vector index back without measuring it on a connection that
  does not prepare statements (`prepare_threshold=None`): psycopg prepares after five
  executions, and a generic plan cannot use a partial index, so a batch evaluation silently
  measures exact search while the agent gets the index (ADR 0013). Run
  `eval/external` and the curated evaluation after any search change.

**NR diagnostic:** replaced by `python -m tests.test_extraction_nr` (snapshot diff per
NR and fixed cases) and `python -m scripts.audit_extraction` (expected: no suspect listed).
Expected test output today: `ok`.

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

Expected: 841 articles, empty lists, `ended == 0`, `open_lines` 6.

## Prompt for the next session

```text
Read AGENTS.md and docs/plan.md in C:\WS\nr-clt-rag. Work on Next item 2: answers that mix
the model's own knowledge with a valid citation, and the partial answers in
eval/external_results.md. Rerun both agent evaluations after each prompt change. Explain
the decisions as you go, in Portuguese; I want to learn chunking and search hands-on.
```
