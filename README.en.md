# nr-clt-rag

[Português](README.md) | **English**

An assistant that answers questions about Brazilian labour law (CLT) and three workplace
safety standards (NR-10, NR-11 and NR-12). Each answer cites the exact article or item it
relies on, and every citation is checked in code.

## The problem

Questions like "can I sell part of my vacation?", "what guards does this machine need?" or
"how close can I get to a 13.8 kV line?" have exact answers, but finding them is hard:

- **The Regulatory Standards (NRs) are long PDFs.** NR-12 alone has more than 1000 items in
  12 annexes, with tables, glossaries and revoked items still printed beside the ones in
  force.
- **The official CLT keeps every past wording.** The Planalto page keeps each old version of
  an article, struck through, next to the current text.
- **A generic chatbot makes up article numbers or quotes repealed text.** In this domain, a
  plausible answer citing the wrong provision is worse than no answer.

## What it does

- **Answers in Portuguese with citations** in the form `[CLT, art. 143, § 1º]` or
  `[NR-12, Anexo X, item 1.3]`.
- **Checks every citation in code** against the passages actually retrieved in that run. An
  answer with no valid citation becomes a refusal.
- **Refuses when the indexed text does not answer.** It does not fill gaps from the model's
  memory.
- **Indexes only the text in force.** Repealed wordings and revoked items are dropped at
  extraction.

Every source is public and official (gov.br, planalto.gov.br). Personal project; not legal
advice.

## Examples

> **Posso vender parte das minhas férias?** *(Can I sell part of my vacation?)*
>
> Sim. Você pode converter em abono pecuniário até **1/3 das férias** — em geral, 10 dias
> quando o direito é de 30 — recebendo por esses dias o valor da remuneração correspondente.
> [CLT, art. 143] O pedido deve ser feito até **15 dias antes do fim do período
> aquisitivo**. [CLT, art. 143, § 1º] Para férias coletivas, a conversão depende de acordo
> coletivo entre o empregador e o sindicato da categoria. [CLT, art. 143, § 2º]

Three citations down to the parágrafo, from one model call.

> **Quais as regras de segurança para uma máquina prato rotativo?** *(What are the safety
> rules for a rotary-table machine?)*
>
> Para a **máquina prato rotativo (dublar)**, a NR-12 exige:
> - Proteções fixas nas laterais, na parte superior e na traseira [...]
>   [NR-12, Anexo X, item 10.1]
> - Dispositivo de restrição mecânica no prato rotativo; o espaço entre esse dispositivo e o
>   platô de prensagem deve ser de, no máximo, **4 mm**. [NR-12, Anexo X, item 10.1]
> - [...]
>
> O Anexo X também dispensa da parada de emergência as máquinas que não tenham esse
> dispositivo citado entre seus requisitos específicos. [NR-12, Anexo X, item 1.3]

The last sentence comes from the annex's general provisions, which no search for "prato
rotativo" returns. The agent brings them in at answer time ([The agent](#the-agent)).

> **Qual a distância da zona de risco numa instalação de 13,8 kV?** *(What is the risk-zone
> distance for a 13.8 kV installation?)*
>
> Para uma instalação de **13,8 kV**, a tensão está na faixa de **10 a menos de 15 kV**: o
> raio da **zona de risco é 0,38 m** a partir da parte energizada; o da zona controlada é
> 1,38 m. [NR-10, Anexo II]

The answer is in a table that the PDF stores one cell per line. The table is rebuilt during
extraction, one self-describing row per voltage range ([Ingestion](#ingestion)).

## What the measurements showed

Each decision was measured before it was kept. The findings that surprised most:

- **Chunking by the law's own structure beats fixed windows**: on the 181 external
  questions, recall@5 0.96 against 0.85, with half the tokens per answer.
- **Hybrid search (vector + full-text) lost to vector search alone.** Postgres full-text
  ranking has no IDF, so a rare word weighs the same as a common one.
- **Upper case hurts embeddings.** The same definition ranked 13th when written "CESTO
  SUSPENSO" and 1st when written "Cesto suspenso".
- **Extraction fails silently.** A comparison of every extracted item against the raw PDF
  found a whole annex part swallowed by an earlier item, and definitions that were never
  indexed. Nothing raised an error; the only symptom would have been worse answers.
- **The vector index was lying to the evaluation.** The evaluation was measuring exact search
  while the agent used an approximate index that lost the right answer for 5% of the
  questions. Details below.

## Results

Two answer keys, 236 questions in all, plus 20 out-of-scope ones:

- **External: 181 questions and 15 out of scope.** ChatGPT wrote them from the raw PDFs and
  HTML, without seeing the extracted text, and they cover every annex. This is the main
  test, described further down.
- **Curated: 55 questions and 5 out of scope**, written during development, with expected
  provisions taken from the extracted text.
  - By kind: 19 paraphrase, 28 using the law's own vocabulary, 6 naming a reference, 1 whose
    answer is not in the corpus and 1 that depends on an annex's general provisions.
  - By source: 23 CLT, 16 NR-12, 10 NR-10 and 6 NR-11.

Method in [ADR 0008](docs/adr/0008-retrieval-evaluation.md). Full tables:

- retrieval: [`eval/external_retrieval.md`](eval/external_retrieval.md) and
  [`eval/results.md`](eval/results.md);
- agent: [`eval/external_results.md`](eval/external_results.md) and
  [`eval/agent_results.md`](eval/agent_results.md).

**Retrieval**, top 5 of the default search (vector + exact-reference shortcut), against the
alternatives, on both keys:

| chunking | search | external (181): recall@5 | MRR@10 | tokens in top 5 | curated (55): recall@5 | MRR@10 | tokens in top 5 |
|---|---|---|---|---|---|---|---|
| **structural** | **vector + reference shortcut** | **0.96** | **0.87** | **644** | **0.91** | **0.83** | **764** |
| structural | hybrid (vector + full-text, RRF) | 0.88 | 0.68 | 960 | 0.89 | 0.72 | 1040 |
| structural | vector only | 0.95 | 0.86 | 645 | 0.82 | 0.73 | 752 |
| structural | full-text only | 0.45 | 0.30 | 1311 | 0.44 | 0.33 | 1341 |
| fixed 1000 chars | vector + reference shortcut | 0.85 | 0.72 | 1424 | 0.91 | 0.74 | 1437 |

**Agent** (`gpt-6-luna`, low reasoning effort), on the 55 curated questions. The external
key's result is further down.

| retrieved | cited | invalid citations | out of scope refused | model calls / question | USD / question | s / question |
|---|---|---|---|---|---|---|
| 0.98 | 0.98 | 1 | 5 / 5 | 1.1 | 0.0004 | 2.9 |

*Retrieved*: an expected provision was among the passages the agent read. *Cited*: an
expected provision is among the answer's valid citations. Out-of-scope refusals are matched
against the fixed refusal text, so a refusal in other words does not count.

What these numbers say and do not say:

- Structural chunks beat fixed windows with about half the tokens per answer. On the
  external key they also win on recall (0.96 against 0.85). On the curated key they tie on
  recall and win on rank (MRR 0.83 against 0.74).
- The reference shortcut barely matters on the external key (0.96 against 0.95 for vector
  alone), which has few questions naming an article or item. On the curated key it is worth
  0.09 of recall.
- Hybrid search lost to vector search. Postgres `ts_rank_cd` has no IDF: in "regras de
  descanso durante a datilografia", "datilografia" (4 chunks) weighs the same as "durante"
  (88). RRF rewards the chunks both lists agree on, which pushed right answers down
  ([ADR 0009](docs/adr/0009-default-search-vector-and-shortcut.md)). BM25 is not available on
  the free Supabase plan.
- On the curated key one question moves recall by 0.018; on the external key, by 0.006. The
  agent figures are one run per question, and model output varies between runs.
- The 16 NR-10 and NR-11 questions were written after reading the extracted text, and all hit
  in the top 5. Questions from someone who has not read the text are harder: several of the
  user's 9 CLT and NR-12 questions exposed real misses. That is what the external key below
  is for.

**External answer key, end to end.** 181 questions plus 15 out-of-scope ones, written by ChatGPT from
the raw PDFs and HTML ([prompt](eval/external/PROMPT.md)). Each question carries a literal
quote from the source. Before anything runs, each quote is looked up in the extracted items:
all 181 were found under the provision the writer named, with no text lost by extraction.
An LLM judge compares the agent's answer with the writer's answer
([`eval/external_results.md`](eval/external_results.md)):

| recall@5 | retrieved | cited | correct | partial | wrong | refused | out of scope refused |
|---|---|---|---|---|---|---|---|
| 0.96 | 0.99 | 0.98 | 171 | 8 | 0 | 2 | 12 / 15 |

The partial answers leave out a condition or an exception of the provision. Two of the three
out-of-scope misses are refusals in other words.

**The vector index was lying to the evaluation**
([ADR 0013](docs/adr/0013-exact-vector-search.md)). The first external run had 5 wrong
answers. Four of them were NR-11 questions whose expected chunk the retrieval evaluation
ranked first.

- After the NR-10, NR-11 and CLT loads, the planner had started using the approximate HNSW
  index.
- The agent, with one or two searches per connection, got the index.
- The evaluation, with hundreds of searches on one connection, got prepared statements.
  Their generic plan cannot use a partial index, so it scans every row: exact search.

The index lost the expected chunk from the top 10 for 11 of 236 questions, and still 4 after
a `REINDEX`. The index is gone: an exact scan of about 2200 vectors takes 15 ms, and the
evaluation now measures what the agent gets. Wrong answers went from 5 to 0.

A later parameter sweep measured the cost of tuning the index instead of dropping it
([`eval/hnsw_bench.md`](eval/hnsw_bench.md)): with pgvector's defaults, a fresh index loses
15 of the 236 questions. With `m = 32` and `ef_search = 200` it loses none and answers in
1.8 ms, against 13 ms for exact search. At this size the gain does not pay for the extra
moving parts; with a much larger corpus, that is the configuration to start from, measured
the same way.

## How it works

### Ingestion

```mermaid
flowchart LR
    A[gov.br PDFs<br/>planalto.gov.br HTML] -->|download, sha256| B[data/raw]
    B -->|extract_nr<br/>PyMuPDF| C[items per NR<br/>number, text, hierarchy]
    B -->|extract_clt<br/>BeautifulSoup| D[articles and provisions<br/>struck text removed]
    C --> E[chunk<br/>structural + fixed]
    D --> E
    E -->|text-embedding-3-small<br/>through the usage ledger| F[(Postgres + pgvector<br/>chunks, sources, model_usage)]
```

- **Only the text in force is indexed**
  ([ADR 0004](docs/adr/0004-official-sources-and-text-in-force.md)). The Planalto CLT keeps
  every past wording of an article, struck through with `<strike>` or CSS. Indexing them
  would let the model quote a repealed rule with a valid-looking citation. The extractor
  drops them, along with fully repealed articles and stamps from provisional measures that
  have lapsed.
- **One extractor for three NR PDFs** ([ADR 0011](docs/adr/0011-nr-extraction-across-pdfs.md)).
  - **The problem:** the PDFs lay out the same kind of text differently. Lists inside items
    restart at 1, revoked items are still printed, the glossary sits in the body, a table
    comes out one cell per line, and page numbers land inside sentences.
  - **The rules:** a number counts as an item only if it can follow the previous one,
    revoked items are dropped, and the table is rebuilt one self-describing row per voltage
    range.
  - **The check:** after each change NR-12 is re-extracted and diffed. That caught several
    rules that fixed one PDF and broke another, and three NR-12 definitions the first
    extractor had been dropping without a trace.
- **Extraction audit** ([ADR 0012](docs/adr/0012-extraction-audit-and-tables.md)).
  `scripts/audit_extraction.py` checks every extracted item against the raw source, with no
  model:
  - word 5-gram coverage (text lost or inserted);
  - numbering gaps;
  - cut sentences;
  - flattened tables;
  - subtitles kept as items.

  Known noise (headers, revoked text, annex markers) is classified and counted, not listed.
  Its first run found:
  - NR-12 Anexo I part B, a second list numbered from 1, swallowed into item 1.4;
  - two quadros flattened into unreadable runs of numbers;
  - a form's fields indexed as items 9 to 16 of Anexo XII;
  - two CLT provisions that only say "Revogado." indexed as law.

  Quadros are now read from the PDF's table cells, one self-describing line per row.
  `tests/test_extraction_nr.py` keeps a snapshot per source and the fixed cases.
- **Structural chunking** ([ADR 0003](docs/adr/0003-structural-chunking.md)): one chunk per
  NR item or CLT article, so every chunk maps to a citable reference.
  - Short items merge into their parent. Long ones split by alínea or parágrafo, repeating
    the caput in each part.
  - The embedded text carries the hierarchy path ("NR-12 > Anexo X - Máquinas para
    fabricação de calçados e afins > Máquina prato rotativo (dublar)"), which tells the
    vector what an item like "10.1" is about.
  - Upper-case titles go to sentence case first: "o que é um cesto suspenso?" scored 0.531
    against "CESTO SUSPENSO: ..." and 0.598 against "Cesto suspenso: ...", rank 13 against
    rank 1.
  - A fixed-size baseline (1000 characters, 120 overlap) is loaded alongside for comparison.
- **Every paid model call goes through a ledger** with registered prices and a spending cap
  ([ADR 0006](docs/adr/0006-usage-ledger-and-spending-cap.md)). Loading the whole CLT costs
  about USD 0.007; the whole project has spent under USD 1.

### Search

`src/retrieval/hybrid_search.py`, default mode `vector`:

1. **Exact-reference shortcut.** References named in the question ("art. 59, § 2º", "item
   12.6", "Anexo VIII, item 2.7") are parsed by regex, and the matching chunks are pinned
   first. Embeddings are poor at telling "art. 59" from "art. 58". The shortcut takes
   reference questions from 0.25 to 1.00 recall.
2. **Vector search** over the structural chunks: cosine distance, exact scan with no vector
   index ([ADR 0013](docs/adr/0013-exact-vector-search.md)).
3. Full-text (`pt_unaccent` config, stopwords dropped before `unaccent`) and RRF fusion
   (k = 60) remain behind `--mode hybrid|fulltext` for comparison.

### The agent

```mermaid
flowchart LR
    S((start)) --> R[retrieve<br/>literal question, k = 10]
    R --> M[model<br/>gpt-6-luna]
    M -->|tool calls| T[tools<br/>SearchPassages, GetItem]
    T --> M
    M -->|answer| F[finish<br/>check citations]
    F --> E((end))
```

The agent is an explicit LangGraph graph in `src/agent/graph.py`
([ADR 0010](docs/adr/0010-agent-retrieve-first-verified-citations.md)).

- **Retrieve first.** The literal question is searched before the model acts. When the model
  wrote its own first query, answers its rewrites dropped were lost, and it cost an extra
  call.
- **Two tools.**
  - `SearchPassages` runs the model's own follow-up queries.
  - `GetItem` fetches a provision by reference.

  Every passage carries a **"Citado por"** line: the provisions whose text mentions it, found
  by regex at query time. That is how the agent gets from art. 29 (the duty to record the
  admission date) to art. 29-A (the fine), a two-hop question that no single chunk answers.
- **Annex general provisions.** Passages from a multi-section NR-12 annex bring that annex's
  general section with them at answer time.
  - Embedding the general section in every chunk would make the annex's machines look alike
    to the search.
  - Adding it after retrieval costs tokens but not ranking.

  This is where the emergency-stop exemption in the example above comes from.
- **Verified citations.** Citations use one label per bracket (`[CLT, art. 59, § 2º]`). The
  `finish` node checks each one against the labels the tools showed in this run. An alínea
  or inciso is valid through its parent. An answer with no valid citation is replaced by the
  refusal.
- **At most 6 model calls.** The last call has no tools, so the loop always ends with an
  answer.

## Limitations

- **The citation check proves a label was retrieved, not that the passage supports the
  sentence.** A correct citation with a wrong claim passes. Asked which OSHA rule covers
  lockout in the United States, the agent named 29 CFR 1910.147 from its own knowledge and
  said it was outside the sources. It also cited NR-12 item 12.11.3 for the Brazilian rule:
  one valid citation, so the check let it through.
- **Values set outside the corpus are not answered.** "Qual é o salário mínimo atual?": the
  CLT defines the minimum wage (art. 76) but a federal law sets its value each year. The
  agent says so and cites art. 76: correct, but not useful.
- **Superseded provisions without express repeal are indexed as written.**
  - Art. 120 still sets the fine for paying below the minimum wage in "cinquenta e dois mil
    cruzeiros".
  - Its chapter still speaks of regional minimum wages, which the 1988 Constitution unified.

  The agent quotes art. 120 with a note on the currency; nothing flags such provisions in the
  index.
- **Repealed articles are not indexed**, so "was art. X repealed?" cannot be answered. A
  definition can outlive its rule: NR-10 item 10.14.1 (direito de recusa, the right to refuse
  unsafe work) was revoked in 2019, and the rule now lives in NR-01, which is not indexed.
  The NR-10 glossary still defines "Direito de Recusa", and the agent answers from that
  definition.
- **Similar rules in different standards compete.** For "Operador de empilhadeira precisa de
  cartão de identificação?" (does a forklift operator need an ID card?), NR-12 12.16.10
  (self-propelled machines) ranks above NR-11 11.1.6 (motorised transport equipment). Both
  are retrieved, and the answer has to tell them apart.
- **The NR extractor has one named exception per unusual annex** (the NR-10 table and
  training curricula). A new NR needs the same inspection.
- **Retrieval misses are real.** "Proteção nas partes que podem machucar" (protection on the
  parts that can hurt you; expected: NR-12 item 12.5.1) fails in every configuration:
  vector search returns items that presuppose guards. Two-hop questions depend on the model
  following "Citado por".
- References below parágrafo level ("art. 482, alínea f") resolve to the article.
- CLT tables are kept only when they continue a sentence; the annexed activity tables after
  art. 922 are not indexed.
- Not legal advice. The corpus is a snapshot (hashes and dates in `data/sources.json`).

## Comparison with NotebookLM

The same NR PDFs and the Planalto CLT were loaded into NotebookLM, which reads whole
documents instead of retrieved passages:

- **"Regras de segurança para uma máquina prato rotativo"** (safety rules for a rotary-table
  machine): NotebookLM gave the Anexo X emergency-stop exemption, which this agent missed at
  the time. The annex general-provisions step above was added because of it, with an
  evaluation question that measures it.
- **"Multa por pagar abaixo do mínimo"** (fine for paying below the minimum wage):
  NotebookLM cited the right passage, art. 120 in force ("cinquenta e dois mil cruzeiros",
  fifty-two thousand cruzeiros). But it wrote "50 a 2.000 cruzeiros", reading "cinquenta e
  dois mil" as "cinquenta a dois mil" (fifty to two thousand). Its source view also keeps all
  four versions of art. 120, the struck ones marked. A right citation with a wrong claim: the
  same limit this project's citation check has.

Long context sees cross-references that retrieval misses. It does not make the reading more
reliable, and it keeps the repealed wordings next to the text in force.

## Running it

Requires Python 3.12, a Postgres with pgvector (a free Supabase project, or the
`docker-compose.yml` here) and an OpenAI API key.

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # bin/ on Linux/macOS
cp .env.example .env                       # DATABASE_URL, OPENAI_API_KEY, BUDGET_USD
python -m scripts.apply_schema
python -m src.ingest.download
python -m src.ingest.extract_nr NR-10 NR-11 NR-12
python -m src.ingest.extract_clt
python -m scripts.audit_extraction         # extracted items against the raw source
python -m tests.test_extraction_nr         # snapshots and known extraction bugs
python -m src.ingest.chunk NR-10 NR-11 NR-12 CLT
python -m src.index.load NR-10             # then NR-11, NR-12, CLT
python -m src.agent.graph                  # interactive; or pass a question, --trace
python -m src.eval.run                     # retrieval evaluation
python -m src.eval.agent_run               # agent evaluation
python -m src.eval.external run            # external answer key, with an LLM judge
```

An answer from the command line:

```text
$ python -m src.agent.graph "posso vender parte das minhas férias?"
Sim. Você pode converter em abono pecuniário até **1/3 das férias** [...] [CLT, art. 143]
[...]
[1 model calls | valid citations: 3 | refused: False | USD 0.00046]
```

On Windows, set `PYTHONIOENCODING=utf-8` to see accents in the console. All commands are
listed in [`AGENTS.md`](AGENTS.md).

## Repository

| Path | Contents |
|---|---|
| `src/ingest/` | download, extraction (NR PDFs, CLT HTML), chunking |
| `src/index/` | embeddings and load |
| `src/retrieval/` | vector, full-text and hybrid search; reference shortcut |
| `src/agent/` | LangGraph graph, tools, citation check |
| `src/eval/` | retrieval, agent and external-key evaluation |
| `src/ledger.py` | model prices, spending cap, usage log |
| `scripts/` | schema, migrations, extraction audit, usage report |
| `sql/` | schema and numbered migrations |
| `eval/` | questions, answer keys, saved results |
| `docs/adr/` | architecture decisions, English and [Portuguese](docs/adr/pt-br/README.md) |
| `docs/plan.md` | state and next steps |

Stack: Python, PostgreSQL 17 + pgvector, OpenAI embeddings and chat models, LangGraph.

## License

Code under the [MIT License](LICENSE). The repository does not redistribute the text of the standards: the download starts from the official sources listed in `data/sources.json`. Brazilian statutes and official acts are not protected by copyright (Law 9.610/98, art. 8, IV). This project is not legal advice.
