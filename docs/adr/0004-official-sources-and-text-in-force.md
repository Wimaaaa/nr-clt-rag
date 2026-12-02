# ADR 0004: Official sources; index only the text in force

- **Status:** accepted
- **Date:** 2026-12-02

## Context

- The NRs in force are published by the Ministry of Labour (MTE) as consolidated PDFs, on
  one page per standard reachable from
  <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho/seguranca-e-saude-no-trabalho/ctpp-nrs/normas-regulamentadoras-nrs>.
- NR-10 has two published versions: the 2019 one (in force until 2027-05-31) and the one from
  Portaria MTE nº 737/2026, in force from 2027-06-01.
- The CLT compiled by the Planalto
  (<https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452.htm>) shows repealed wordings
  next to the ones in force: struck through with `<strike>`, struck through with CSS
  `text-decoration: line-through`, or marked "Vigência encerrada". The file is windows-1252
  with no declared charset.
- A RAG that indexes repealed wording cites law that no longer applies, and the citation
  looks correct.

## Decision

- Download from the official source and keep the original in `data/raw/` (outside git),
  with SHA-256, download date, version and validity in `data/sources.json` (in git).
- Index **only the text in force on the load date**. NR-10: the 2019 version, with
  `valid_until = 2027-05-31`.
- In the CLT, drop struck wordings (`<strike>`, `<s>`, `<del>` and CSS `line-through`) and
  wordings whose validity has ended. Annotations such as "(Redação dada pela Lei nº 13.467,
  de 2017)" leave the text and go to the metadata.
- "Vigência encerrada" is a red stamp, outside the strike, linking to the Congress
  declaratory act of a lapsed provisional measure (MP 905/2019, MP 808/2017, MP 955/2020).
  The lapsed wording itself is always struck (550 of 550 stamps stand alone once struck text
  is removed), so the rule is: drop the stamp, and drop the unnumbered heading right before
  it, which belongs to the lapsed article ("Trabalho aos domingos" from MP 905, "Gorjetas"
  before the lapsed art. 457-A). Left alone, those headings slid onto the next article in
  force.
- The SHA-256 of an HTML source is computed without `<script>` elements: Planalto's load
  balancer injects a random token in every response (two downloads seconds apart differed
  only in `<script id="f5_cspm">`). Hashing the extracted text was rejected because the hash
  would then change whenever the extractor changes.
- Treat the Planalto and MTE texts as the practical reference; the official one is the
  Diário Oficial.

## Alternatives considered

- **Index every version with a validity interval and filter by the question's date:** the
  right design for a real legal system, and it would answer "what applied in 2016". Out of
  scope for the deadline; the 2027 NR-10 is the natural test case if it is done.
- **Secondary sources (annotated-law websites):** cleaner HTML, but no guarantee of being up
  to date and no official authority.

## Consequences

- Reload when a regulation changes: comparing the hash in `sources.json` reveals the change.
- On 2027-06-01 the indexed NR-10 stops being the one in force.
- Fully repealed articles are not indexed; the system does not answer "art. X was repealed".
