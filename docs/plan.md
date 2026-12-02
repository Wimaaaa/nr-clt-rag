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
| 5. Evaluation | `eval/questions.jsonl` (20 to 30), recall@5 and MRR in 4 configurations | to write | **next** |
| 6. NR-10 and NR-11 | extraction with `extract_nr`, load | 0003, 0004 | pending |
| 7. Agent | LangGraph, `search_passages` and `get_item` tools, citations, refusal | to write | pending |
| 8. Publication | README with diagram, metrics and limitations; public repository | — | pending |

## State on 2026-12-02, end of phase 4

**Verified:**
- Supabase: Postgres 17.12, pgvector 0.8.2, unaccent; tables `sources`, `chunks`,
  `model_usage`. Migrations 001 to 004 applied (003: text search config `pt_unaccent`; 004:
  stopwords dropped before `unaccent`; `tsv` and its GIN index recreated each time).
- `eval/questions.jsonl` started with 6 questions (format in `eval/README.md`); the user will
  add their own.
- Hybrid search (`src/retrieval/hybrid_search.py`, ADR 0007): full-text with OR between
  lexemes + vector, top 20 of each fused by RRF k = 60; references named in the question are
  pinned first (`ref_lookup.py`, equality against `metadata.refs`, NR headings fall back to
  children). Manual checks in ADR 0007: art. 143, 59, 482, 12.6.3 first; "item 12.6" and
  "Anexo VIII, item 2.7" resolved by the shortcut. `tests/test_ref_lookup.py` passes.
- `data/sources.json`: NR-10 (2019), NR-11 (2016), NR-12 (Portaria MTE 344/2024), CLT.
  HTML sources are hashed without `<script>` (CLT `e0856c86…`, stable across downloads).
- NR-12: 1014 items; 997 structural and 395 fixed chunks loaded. Unchanged by this session's
  `chunk.py` refactor (byte-identical output).
- CLT: 841 articles, 1838 provisions, whole CLT (scope decided: no title filter). 957
  structural chunks (one per article; 68 long articles split by parágrafo repeating the
  caput's first line) and 559 fixed chunks loaded with embeddings.
- Vector search on the CLT: "limite de horas extras" -> art. 59 first; "vender parte das
  férias" -> art. 143 first (structural). Details in ADR 0003.
- Ledger: USD 0.0244 spent in total (each full CLT load, both strategies, costs USD 0.0073;
  loaded twice this session).

**Known limitations of the CLT extraction (accepted):**
- Tables are kept only when they continue a sentence (art. 580 rates); the annexed tables
  after art. 922 (quadro de atividades e profissões) are not indexed.
- The heading "Alimentação" sits before art. 457 in the source with no annotation; kept, not
  verified against the Diário Oficial.
- Fully repealed or vetoed articles are not indexed (ADR 0004): the system cannot answer
  "art. X was repealed".

**Known limitations of the hybrid search (accepted, see ADR 0007):**
- A question that is only a reference ("o que diz o art. 59-A?") returns the pinned chunk and
  then noise; phase 7's `get_item` covers it.
- `ts_rank_cd` has no length normalization; the evaluation can test normalization 1 or 32.
- Refs below parágrafo level (inciso, alínea: "art. 482, alínea f") fall back to the article.
- Negation is lost in full-text ("não" is a stopword); vector search still carries it.

**Next (phase 5, evaluation):**
1. Complete `eval/questions.jsonl` to 20 to 30 questions over CLT and NR-12, each with expected refs
   taken from the extracted text (not from memory). Mix paraphrase questions (vocabulary
   differs from the law), vocabulary questions, and a few naming a provision; some typed
   without accents.
2. A runner computing recall@5 and MRR, matching a result when any expected ref is in its
   `refs`. Configurations: {structural, fixed} x {vector, hybrid}; also report hybrid
   `--no-refs` so the shortcut's effect is separate from RRF's.
3. Embedding calls go through the ledger; cache the question embeddings per run so the four
   configurations do not pay four times.
4. ADR for the evaluation method (English + `pt-br/`).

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
Read AGENTS.md and docs/plan.md in C:\WS\nr-clt-rag and start phase 5 (evaluation).
Explain the decisions as you go, in Portuguese; I want to learn chunking and search
hands-on.
```
