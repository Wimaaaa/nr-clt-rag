# ADR 0012: Extraction audit by word 5-grams, quadros from table cells, external quote check

- **Status:** accepted; partly supersedes the "parse tables generically" alternative of 0011
- **Date:** 2026-12-03

## Context

Extraction errors do not raise; they produce worse answers (AGENTS.md). Phase 6 found three
NR-12 definitions silently dropped (Anexo XII cesta aérea, cesto acoplado, cesto suspenso)
by reading the output by hand. Phase 9 asks for a check that finds this kind of loss on all
four sources without a person reading 2,100 items, and for a way to use an answer key
written by another model (ChatGPT, from the same PDFs) without trusting its quotes.

Running a first audit showed what the hand review had missed:

- NR-12 Anexo I has two lettered parts, "A) ..." and "B) ...", each restarting at 1. Part B
  (items B.1 to B.2.2) had been swallowed by item 1.4.
- NR-12 quadros (Anexo I distance C; Anexo XI Quadros I and II) came out flattened: one cell
  per line, "X" marks with no column, a row split across a page break. Anexo XI's quadros were
  part of item 17 (the information plate) and were cited as such.
- The Anexo XII checklist form produced items 9, 13, 14 and 16 out of its field numbers.
- Short subtitles ending in a period (Anexo IX "1.2.6 Do sistema de proteção.") were items,
  and a subtitle's section leaked to the next sibling.
- A page that starts with a cited number ("12.38 ...") was taken as a new item (Anexo VIII
  2.6.4 cut in two).
- CLT: provisions that say only "Revogado." (art. 432 § 2º, art. 433 parágrafo único) were
  indexed; a stray comma after an annotation (art. 525).

## Decision

**Audit (`scripts/audit_extraction.py`, no model, no database).**

- The raw text is read independently of the extractors (`src/ingest/source_text.py`: PDF
  lines minus page header and page numbers; CLT HTML blocks minus struck text), normalized
  (case, accents, quotes, dashes, line-end hyphens, item numbers) and cut into word 5-grams.
  A source word is *covered* if any 5-gram containing it appears in some item; an item word
  is *inserted* if no 5-gram containing it appears in the source.
- Lost words are classified as known noise before they are reported: front matter, annex
  markers and publication blocks, revoked spans (from the item's first line to its
  "(Revogado" note), figure labels, definitions lead-ins, rebuilt tables, and in the CLT
  repealed, vetoed or lapsed text. What remains is a suspect.
- Numbering (gaps, duplicates, numbers at a line start inside an item), shape (cut
  sentences, lower-case starts, upper case not in the source, private-use glyphs, flattened
  tables, verbless one-line items with children) and an annex map complete the report.
  Shape findings that match the source as printed are counted, not listed.
- `tests/test_extraction_nr.py` keeps a snapshot per source (ref, text hash, section hash)
  and the fixed cases of every bug found, and fails on a raw file whose hash differs from
  `data/sources.json`.

**Quadros from table cells.** Under a "QUADRO <roman> -" heading (and on the page after a
page that ended inside a table) the extractor reads PyMuPDF `find_tables` cells and writes
one self-describing line per row ("Quadro I ...: Máquina: Pulverizadores; marcado com X em:
..."). A row cut by a page break is merged into the previous row; a multi-value cell is split
into rows. A quadro that the previous item does not mention ("conforme Quadro I") is its own
item, `Anexo XI:Quadro I`.

**Lettered parts and forms.** A part heading "A) ..." restarts the numbering and prefixes
the refs: `Anexo I:A.1.3`, cited "Anexo I, item A.1.3". A form ("Lista de verificação")
is one item for the rest of its annex.

**External quote check (`src/eval/external.py check`).** Each quote is matched in order
(difflib over word tokens) against single items and pairs of consecutive items; at least 85%
of its words in order counts as found. Found means the item the location names (or one
under it); found-elsewhere means another item; on a tie the location's item wins. A quote
copied in the PDF's table layout (runs of spaces) is matched with its words in any order,
since the extractor rewrote the rows. A quote not found in any item is searched in the raw
text: in force there is an extraction loss (our bug), only in revoked or struck text makes
the question bad, nowhere makes it bad (invented). Only passing questions enter
`eval/external_questions.jsonl`, kept apart from the curated key.

## Alternatives considered

- **Sequence alignment of the whole document** (difflib between the raw stream and the
  concatenated items): exact about order, but one reordered table or moved quadro shifts the
  alignment and reports long false losses, and it is quadratic on a source the size of the
  CLT. 5-grams are order-insensitive, which is right for a check of *whether* text survived; order
  inside an item is the shape checks' job.
- **Exact substring match of each item in the raw text:** fails on every normalized
  difference (sentence-cased titles, rejoined hyphens, rebuilt tables) and says nothing
  about text that is in no item, which is the error that matters.
- **Keep parsing quadros line by line (ADR 0011):** right for NR-10's one table, whose cells
  come out in reading order. The NR-12 quadros have "X" marks whose meaning is the column;
  in text order they are a row of X with no header. `find_tables` reads the grid PyMuPDF
  already detects; it runs only where a quadro heading is.
- **Quadros as chunks of their own, outside the item tree:** would need a second ref scheme;
  an item `Anexo XI:Quadro I` fits the existing citation check.
- **Trust the external key's locations and quotes:** two of 96 NR-12 locations named a
  sentence printed twice (Anexo VI 7.2.1.2 and Anexo VII 2.9); a sample with an invented
  quote scored 0.43. Unverified questions would measure the key, not the system.
- **An LLM to compare quotes:** costs money per question and is not deterministic; the
  normalized match decides all cases seen so far.

## Consequences

- Audit after the fixes (`eval/audit.md`): coverage NR-10 97.27%, NR-11 99.61%, NR-12
  99.74%, CLT 99.73%, every lost word classified as noise; no suspect listed. On the
  extraction before the fixes the same audit lists every error above.
- NR-12: 1042 items (1054 before): Anexo I has 11 items in parts A and B; 10 subtitles and
  4 form fields are no longer items; the form and two quadros are. 1028 structural and 400
  fixed chunks. CLT: 1836 provisions.
- Evaluation after the reload: default search unchanged (recall@5 0.91, MRR@10 0.83, no
  question changed rank); hybrid MRR 0.69 to 0.72; fixed windows MRR 0.77 to 0.74 (windows
  after the changed text shifted). Agent: retrieved 0.98, cited 0.98, no invalid citation.
- Each quadro row repeats the quadro title, so a chunk cut inside a quadro still says what
  it is; the cost is longer text. The form item is crude text, kept so its words are
  searchable.
- `find_tables` depends on PyMuPDF's table detection; a new PDF with quadros drawn
  differently needs the audit's flattened-table check, which is why it stays in the report.
- External key, first batches (NR-10 and NR-12, 121 quotes): 118 found in order, 3 table
  quotes found in any order, none invented, no extraction loss.
