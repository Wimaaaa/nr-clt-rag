# ADR 0011: One NR extractor for three PDFs: sequence-checked numbering, annex forms, sentence case

- **Status:** accepted; the table alternative revisited by 0012
- **Date:** 2026-12-03

## Context

`extract_nr.py` was written against the NR-12 PDF. Phase 6 runs it on NR-10 (2019) and NR-11
(2016), which lay out the same kind of text differently. Run as it was, it would have
produced wrong items without an error (AGENTS.md: extraction errors produce worse answers,
not exceptions):

- NR-10 has bare page numbers and no "Este texto não substitui..." header; "22. Risco: ... das"
  / "13" / "pessoas." would have become glossary item 13.
- A numbered list inside an item restarts at 1 (NR-11 Anexo I, 5.7, "Módulo I ... 9.
  Metodologias de Análise de Riscos"). With `key > last`, "9." after 5.7 is item 9, and the
  real item 6 no longer advances.
- Items revoked with their text still printed ("10.14.5 ... (Revogado pela Portaria SEPRT
  n.º 915/2019)"); NR-12 prints only the number.
- A glossary in the body under "GLOSSÁRIO", numbered "1. Alta Tensão (AT): ..." (NR-10).
- Annexes that are not item lists: a table of radii by voltage, one cell per PDF line (NR-10
  Anexo II), and two training curricula whose topic lists restart at 1 (NR-10 Anexo III).
- A bare "ANEXO II" marker, a publication block between the marker and the title (NR-11),
  "10.2 - MEDIDAS DE CONTROLE", level-3 subtitles, titles over 110 characters, "Acrescentado
  pela Portaria", a glossary term justified one word per line.

## Decision

One extractor with general rules, plus one named exception per layout that is not a list of
items:

- **A number starts an item only if it can follow the last one** (`_follows`): its first
  child, or the next sibling of it or of an ancestor, with a jump of at most 3. Replaces
  `key > last`.
- **Titles and subtitles need their first child next.** A long first-level line (110 to 130
  characters) or a deeper short line with no final period is a heading only when the next
  paragraph is its `.1` child.
- **Revoked items are dropped** when the first line carries "(Revogado"; a revoked alínea
  loses only its line (ADR 0004).
- **Annex forms:** text before an annex's first item is an item whose ref is the annex
  (`Anexo II`); upper-case definitions there are one item per term
  (`Anexo XII:Cesto suspenso`); a body glossary is a block `Glossário` (`Glossário:<term>`,
  cited `[NR-10, Glossário, <term>]`); `WHOLE_SECTIONS` keeps NR-10 Anexo III as one item per
  course.
- **The NR-10 table of radii is rebuilt** as one line per voltage range that names what it
  holds ("Faixa de tensão ≥10 e <15 kV: raio da zona de risco Rr = 0,38 m; raio da zona
  controlada Rc = 1,38 m"), so any part the chunker cuts still reads on its own.
- **Titles and terms wholly in upper case go to sentence case**, keeping "(AT)", "NR-11" and
  roman numerals. Item text stays as printed.
- **Regression check:** after every change, NR-12 is re-extracted and diffed against the
  previous output.

## Alternatives considered

- **One extractor per NR:** no shared rules to break, but three copies of the same parsing
  and of each fix; most rules here (sequence check, page breaks, revoked text) apply to all.
- **Keep `key > last` and filter list entries by shape** (short, ending in ";"): list
  entries and items look alike ("6. Disposições gerais" against "6. Acidentes com
  movimentação ..."); the numbering is the reliable signal.
- **A length threshold alone for titles:** raising 110 to 130 turned three NR-12 requirements
  (115 to 129 characters, e.g. Anexo III 4 "As plataformas móveis devem ser estáveis, ...")
  into titles, and each became the section of every later item in its annex.
- **Parse tables generically** (PyMuPDF `find_tables`, column positions): one table in the
  corpus needs it; the cost of a general parser and of checking it is larger than one
  function that is easy to read. (Revisited in ADR 0012: the NR-12 quadros, found by the
  audit, are read from `find_tables` cells; NR-10's table keeps `_table_rows`.)
- **Keep the printed case:** "o que é um cesto suspenso?" against the same definition scored
  0.531 cosine with "CESTO SUSPENSO:" and 0.598 with "Cesto suspenso:"
  (`text-embedding-3-small`); the definition went from rank 13 to rank 1. Section titles are
  in the embedded path of every chunk, so upper case touched every NR-10 vector.

## Consequences

- NR-10: 130 items (96 body, 31 glossary, Anexo II, Anexo III as 2 courses), 3 revoked items
  dropped (10.13.1, 10.14.1, 10.14.5); 125 structural and 43 fixed chunks. NR-11: 127 items
  (32 body, 95 Anexo I with its 28-term glossary), 11.2.6 dropped; 113 structural and 34
  fixed chunks.
- NR-12 changes, all checked in the diff: QUADRO I of Anexo I gets its ≤ signs; a stray
  page number "165" leaves Anexo XII item 16; 28 items cut by a page break are rejoined;
  figure legends get one entry per line; Anexo XII section titles lose their upper case; and
  three definitions that were silently dropped (cesta aérea, cesto acoplado, cesto suspenso,
  before Anexo XII item 1) are indexed. 1054 items, 1024 structural chunks.
- NR-10 10.14.1 (direito de recusa) is revoked, while the NR-10 glossary still defines
  "Direito de Recusa"; the rule in force is in NR-01, not indexed. The agent answers from the
  definition.
- Evaluation (`eval/results.md`, 55 questions, 16 new on NR-10/NR-11, written after reading
  the extracted text): default search recall@5 0.91, MRR@10 0.83; the 39 earlier questions
  stay at 0.87 / 0.82. All 16 new questions hit in the top 5.
- `WHOLE_SECTIONS` and `_table_rows` are named exceptions for one annex each; a new NR with
  other layouts needs its own inspection, as this one did.
