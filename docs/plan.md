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
| 3. CLT | extraction, chunking by article, load | 0003, 0004 | **in progress** |
| 4. Hybrid search | full-text search, RRF (k = 60), exact-reference shortcut, source filter | to write | pending |
| 5. Evaluation | `eval/questions.jsonl` (20 to 30), recall@5 and MRR in 4 configurations | to write | pending |
| 6. NR-10 and NR-11 | extraction with `extract_nr`, load | 0003, 0004 | pending |
| 7. Agent | LangGraph, `search_passages` and `get_item` tools, citations, refusal | to write | pending |
| 8. Publication | README with diagram, metrics and limitations; public repository | — | pending |

## State on 2026-12-02, night

**Verified:**
- Supabase: Postgres 17.12, pgvector 0.8.2; tables `sources`, `chunks`, `model_usage`.
  Migrations 001 (English names, ledger history preserved) and 002 (cost precision) applied.
- `data/sources.json`: NR-10 (2019), NR-11 (2016), NR-12 (Portaria MTE 344/2024), CLT, hashed.
- NR-12: 1014 items extracted (body, 12 annexes, glossary with 135 terms); 997 structural and
  395 fixed chunks loaded with embeddings.
- Vector search (`python -m src.retrieval.vector_search "question"`) returns items 12.6.x for
  "parada de emergência" and Anexo VIII for "prensas".
- The English rename reproduced the previous results exactly (same counts and similarities).
- Ledger: USD 0.0098 spent (two NR-12 loads plus a few queries).
- CLT: `extract_clt` produces 837 articles with título, capítulo and seção, no struck wording.

**Open in phase 3 (CLT):**
1. Drop wordings marked **"Vigência encerrada"**: they appear unstruck, next to the wording in
   force, in 78 articles (79 before the second download; see item 6), e.g. arts. 153, 155,
   158, 200. Inspect the HTML of one of them
   before choosing the rule.
2. After item 1, check the provisions still duplicated (arts. 153, 429, 570, 832, 879, 896)
   and art. 401 ("Art." in the middle of the text). The diagnostic is at the end of this file.
3. CLT chunking in `chunk.py`: one chunk per article (caput + parágrafos); above 400 tokens,
   split by parágrafo repeating the caput. The chunk `ref` is the article; `metadata.refs`
   lists the provisions (`art. 59, § 2º`). Fixed baseline as for NR-12.
4. Load: `python -m src.index.load CLT`.
5. Scope: whole CLT (about 840 articles, cents) or only the titles on working hours, vacation,
   occupational safety and collective bargaining. Recommendation: whole.
6. The CLT hash changed between two downloads on 2026-12-02 (`4b1da21e…` -> `64b51760…`).
   Diff the two to tell dynamic page content from a real amendment; if dynamic, hash the
   extracted text instead of the raw HTML.

**Pitfalls already solved (do not reintroduce):**
- `.env` must win over Windows environment variables (`load_dotenv(override=True)`).
- The NR-12 in force was renumbered in 2019: item `12.38` from the original sketch does not
  exist. Take the evaluation's expected refs from the extracted text.
- CLT: "Art. . 154" (double dot in the source), "TíTULO VI" (lower-case í with CSS uppercase),
  division names in `<h5>`, `<sup>o</sup>` as ordinal, annexed tables after art. 922,
  repealed text struck by CSS `line-through` as well as `<strike>`.
- In Windows Git Bash, heredocs with non-ASCII characters corrupt text. Edit files with the
  editor tool, not heredoc scripts.
- The VS Code MSSQL extension flags `sql/*.sql` as T-SQL errors; the files are PostgreSQL.

**CLT diagnostic (run after every change to `extract_clt.py`):**

```python
import json, collections
A = [json.loads(l) for l in open("data/interim/clt.jsonl", encoding="utf-8")]
duplicated = [(a["ref"], r) for a in A
              for r, n in collections.Counter(p["ref"] for p in a["provisions"]).items() if n > 1]
art_inside = [a["ref"] for a in A
              if any(l.startswith("Art. ") for p in a["provisions"] for l in p["text"].split("\n")[1:])]
ended = [a["ref"] for a in A if any("Vigência encerrada" in p["text"] for p in a["provisions"])]
print(len(A), duplicated, art_inside, len(ended))
```

Expected at the end of phase 3: empty lists and `ended == 0`.

## Prompt for the next session

```text
Read AGENTS.md and docs/plan.md in C:\WS\nr-clt-rag and continue phase 3 (CLT) with the open
items. Explain the decisions as you go, in Portuguese; I want to learn chunking and search
hands-on.
```
