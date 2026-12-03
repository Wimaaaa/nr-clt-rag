"""Extract the numbered items of an NR (MTE PDF) into data/interim/<nr>.jsonl.

Usage: python -m src.ingest.extract_nr NR-12 [NR-10 NR-11]

One JSONL line per item ("12.6.1", "Anexo VIII:1.1", "Anexo IV:Ação positiva",
"Anexo XII:1:Berço" for a definition inside a numbered item), with clean
text. Merging and splitting items is the chunker's job, not this step's.

How the PDF text is laid out:
- Pages may start with "Este texto não substitui o publicado no DOU" (NR-11, NR-12) and may
  carry a bare page number (NR-10); both are dropped.
- Items are separated by a blank line; alíneas a), b)... come on consecutive lines.
- First-level items of a block (12.6 in the body, "4." in an annex) with short text are
  section titles, not requirements ("10.2 - MEDIDAS DE CONTROLE" too).
- Annexes start at "ANEXO VIII da NR-12" or a bare "ANEXO II" + a title line (after an
  optional publication block: "Criado", "D.O.U.", Portarias, dates), and restart the
  numbering.
- A "GLOSSÁRIO" heading starts a glossary: of the annex it sits in (NR-11 Anexo I), or a
  block of its own in the body ("Glossário:Alta Tensão (AT)", NR-10, numbered "1. Term: ...").
- Numbered lists inside an item restart at 1 (NR-11 Anexo I, 5.7 "Módulo I ... 1. ...; 2. ...").
  A number is a new item only if it is the next one in sequence (see _follows).
- Items revoked with their text still printed ("10.14.5 ... (Revogado pela Portaria ...)")
  are dropped (ADR 0004); so is a revoked alínea.
- An annex without numbered items (NR-10 Anexo II, a table) is one item whose ref is the
  annex itself ("Anexo II"). Annexes listed in WHOLE_SECTIONS keep each top-level heading
  with everything under it (NR-10 Anexo III, two training curricula whose topic lists
  restart at 1). Upper-case definitions before an annex's first item are one item per term
  ("Anexo XII:Cesto suspenso").
- Titles and terms wholly in upper case are put in sentence case (_sentence_case); item text
  is kept as printed.
- The NR-10 Anexo II table of radii comes out one cell per line; _table_rows rebuilds it as
  one self-describing line per voltage range.

After any change, re-extract NR-12 and diff it against the previous output: these rules are
heuristics over three PDFs, and a rule written for one has broken another more than once.
"""
import json
import re
import sys
from dataclasses import asdict, dataclass, field

import pymupdf

from src.config import DATA_INTERIM, DATA_RAW

PAGE_HEADER = "Este texto não substitui o publicado no DOU"
RE_PAGE_NUMBER = re.compile(r"^\d{1,3}$")
RE_ANNEX = re.compile(r"^(?:ANEXO\s+([IVXL]+)\s+da\s+NR-?\s?\d+|ANEXO\s+([IVXL]+)$)", re.I)
RE_PUBLICATION = re.compile(
    r"^(?:Criado|Publicação|D\.O\.U\.|Alterações/Atualizações|Portaria .*|\d{2}/\d{2}/\d{2,4})$")
GLOSSARY_HEADING = "GLOSSÁRIO"
RE_ITEM = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(?:[-–]\s+)?(\S.*)$", re.S)
RE_ITEM_START = re.compile(r"^\d{1,2}(?:\.\d+)+\.?\s+(?:[-–]\s+)?[A-ZÁÉÍÓÚÂÊÔÃÕÇ]")
RE_AMENDMENT = re.compile(
    r"\s*\((?:Alterad[oa]|Incluíd[oa]|Inserid[oa]|Acrescentad[oa]|Revogad[oa]|Redação dada)"
    r"[^)]*\)", re.S)
RE_REVOKED = re.compile(r"\(Revogad[oa]")
RE_GLOSSARY_TERM = re.compile(r"^([A-ZÁÉÍÓÚÂÊÔÃÕÇ][^:]{1,80}):\s")
RE_GLOSSARY_NUMBER = re.compile(r"^\d+\.\s+")
RE_ONE_WORD = re.compile(r"^[^\s\d][^\s]*$")
RE_FIGURE = re.compile(r"^Figura\s+\d+\s*[:.–-]")
# alínea, inciso, bullet, entry of a numbered list ("1. introdução à segurança")
RE_LOGICAL_BREAK = re.compile(r"^(?:[a-z]\)|[IVXL]+\s*[-–]|•|\d{1,2}\.\s+\D)")
# Symbol-font glyphs PyMuPDF returns as private-use code points (NR-10 Anexo II table).
SYMBOLS = str.maketrans({"": "<", "": ">", "": "≥", "": "≤"})
TITLE_MAX = 110  # characters; above this a first-level item is a requirement, not a title,
LONG_TITLE_MAX = 130  # unless it is followed by its first child and stays under this
SUBTITLE_MAX = 150  # a deeper item this short, with no final punctuation and followed by its
                    # first child, is a subtitle ("10.2.8 MEDIDAS DE PROTEÇÃO COLETIVA", NR-11
                    # Anexo I "2.4 Cavaletes", "2.6 Movimentação de chapas com uso de cabos ...")
MAX_GAP = 3      # a numbering jump above this is a list entry or a reference, not an item
BODY = "body"
GLOSSARY = "Glossário"
WHOLE_SECTIONS = {("NR-10", "Anexo III")}


@dataclass
class Item:
    standard: str
    block: str                 # "body" or "Anexo VIII"
    block_title: str           # title of the NR or of the annex
    number: str                # "12.6.1", "1.1" or the glossary term
    section_title: str
    page: int
    lines: list[str] = field(default_factory=list)
    amendments: list[str] = field(default_factory=list)

    @property
    def ref(self) -> str:
        if self.block == BODY:
            return self.number
        return f"{self.block}:{self.number}" if self.number else self.block


def _lines_with_page(pdf_path) -> list[tuple[int, str]]:
    doc = pymupdf.open(pdf_path)
    lines = []
    title_pending, title_idx = False, None
    for page_no, page in enumerate(doc, start=1):
        page_lines = [l.strip().translate(SYMBOLS) for l in page.get_text().splitlines()]
        filled = [i for i, l in enumerate(page_lines) if l]
        edges = {filled[0], filled[-1]} if filled else set()
        for i, line in enumerate(page_lines):
            if line == PAGE_HEADER:
                continue
            # A page number is a bare number close to the page's own, at the top or bottom of
            # the page; any other bare number is a table cell (NR-12 Anexo I, QUADRO I, ends
            # a page with "850").
            if RE_PAGE_NUMBER.match(line) and i in edges and abs(int(line) - page_no) <= 1:
                continue
            # The annex marker, its title and a glossary heading do not always have blank
            # lines around them; force each to be a paragraph of its own.
            if RE_ANNEX.match(line) or line == GLOSSARY_HEADING:
                lines += [(page_no, ""), (page_no, line), (page_no, "")]
                title_pending, title_idx = line != GLOSSARY_HEADING, None
                continue
            if title_pending and title_idx is None and RE_PUBLICATION.match(line):
                continue  # publication block between the annex marker and its title
            if title_pending and line:
                # upper-case title, possibly over several lines; "1. CURSO BÁSICO" after
                # "TREINAMENTO" is the first heading of the annex, not part of its title
                if line.isupper() and not line[0].isdigit():
                    if title_idx is None:
                        lines += [(page_no, line), (page_no, "")]
                        title_idx = len(lines) - 2
                    else:
                        p0, t0 = lines[title_idx]
                        lines[title_idx] = (p0, f"{t0} {line}")
                    continue
                title_pending = False
            lines.append((page_no, line))
        lines.append((page_no, ""))  # a page break also separates paragraphs
    return _merge_one_word_runs(lines)


def _merge_one_word_runs(lines):
    """Justified text sometimes comes out one word per line ("Profissional⏎capacitado:⏎
    Trabalhador⏎que", NR-11 glossary). Three or more such lines in a row are one line, so a
    glossary term at its start is seen as a line start again."""
    out, run = [], []

    def flush():
        if len(run) >= 3:
            out.append((run[0][0], " ".join(w for _, w in run)))
        else:
            out.extend(run)
        run.clear()

    for page_no, line in lines:
        if line and RE_ONE_WORD.match(line) and not RE_LOGICAL_BREAK.match(line):
            run.append((page_no, line))
        else:
            flush()
            out.append((page_no, line))
    flush()
    return out


def _paragraphs(lines):
    """Group lines into paragraphs (separated by blank lines).

    Lines wrapped by the layout are joined with a space; alíneas and incisos keep their
    own line, because that break is logical and the chunker may need it.
    """
    current, page = [], None
    for page_no, line in lines:
        if not line:
            if current:
                yield page, current
            current, page = [], None
            continue
        # An item number after a closed sentence starts a paragraph even with no blank line
        # before it (NR-10: "(Texto dado pela Portaria ...)" then "10.1 OBJETIVO ...").
        if current and RE_ITEM_START.match(line) and current[-1].endswith((".", ";", ":", ")")):
            yield page, current
            current, page = [], None
        if page is None:
            page = page_no
        new_definition = (current and current[-1].endswith(".")
                          and RE_GLOSSARY_TERM.match(line))
        if current and not RE_LOGICAL_BREAK.match(line) and not new_definition:
            current[-1] = _join(current[-1], line)
        else:
            current.append(line)
    if current:
        yield page, current


def _join(a: str, b: str) -> str:
    # word hyphenated by the layout: "equipa-" + "mento"
    if a.endswith("-") and b[:1].islower():
        return a[:-1] + b
    return f"{a} {b}"


RE_KEEP_UPPER = re.compile(r"^\(.*\)$|\d|^[IVXL]+$")


def _sentence_case(text: str) -> str:
    """"MEDIDAS DE PROTEÇÃO COLETIVA" -> "Medidas de proteção coletiva", keeping "(AT)", "NR-11"
    and roman numerals. Text not wholly upper-case is returned unchanged.

    Upper case costs similarity: "o que é um cesto suspenso?" against the same definition
    scored 0.531 with "CESTO SUSPENSO:" and 0.598 with "Cesto suspenso:" (text-embedding-3-
    small), and section titles are embedded in the path of every chunk.
    """
    if not text.isupper():
        return text
    words = [w if RE_KEEP_UPPER.search(w) else w.lower() for w in text.split(" ")]
    out = " ".join(words)
    return out[:1].upper() + out[1:]


def _key(number: str) -> tuple[int, ...]:
    return tuple(int(p) for p in number.split("."))


def _follows(key: tuple[int, ...], last: tuple[int, ...]) -> bool:
    """Whether `key` can be the item after `last`: its first child (5.7 -> 5.7.1), or the
    next sibling of `last` or of one of its ancestors (5.7 -> 5.8, 5.7 -> 6), allowing a jump
    of up to MAX_GAP for items missing from the text.

    A plain `key > last` lets a numbered list inside an item ("9. Metodologias de Análise
    de Riscos" under 5.7) pass for item 9, and then the real item 6 no longer advances.
    """
    if not last:
        return True
    if key[:len(last)] == last and len(key) == len(last) + 1:
        return 1 <= key[-1] <= MAX_GAP
    level = len(key) - 1
    return (level < len(last) and key[:level] == last[:level]
            and 0 < key[level] - last[level] <= MAX_GAP)


def extract(standard: str, pdf_path) -> list[Item]:
    prefix = standard.split("-")[1].lstrip("0")  # "NR-12" -> "12"
    paragraphs = list(_paragraphs(_lines_with_page(pdf_path)))

    # The body starts at the last "12.1 ..." before the first "12.1.1 ..." (skips cover and TOC).
    first_item = next(i for i, (_, p) in enumerate(paragraphs)
                      if p[0].startswith(f"{prefix}.1.1 "))
    start = max(i for i in range(first_item)
                if re.match(rf"^{prefix}\.1\.?\s", paragraphs[i][1][0]))

    nr_title = next(p[0] for _, p in paragraphs[:start] if p[0].startswith("NR"))
    items: list[Item] = []
    block, block_title, title_level = BODY, nr_title, 2
    section, top_section, last, last_was_title = "", "", (), False
    glossary = awaiting_annex_title = False

    for idx in range(start, len(paragraphs)):
        page, lines = paragraphs[idx]
        following = paragraphs[idx + 1][1][0] if idx + 1 < len(paragraphs) else ""
        first = lines[0]

        m = RE_ANNEX.match(first)
        if m:
            block = f"Anexo {(m.group(1) or m.group(2)).upper()}"
            title_level, last, last_was_title, top_section = 1, (), False, ""
            awaiting_annex_title, glossary = True, False
            continue
        if awaiting_annex_title:
            block_title = first
            glossary = "GLOSS" in block_title.upper()
            section = block_title.capitalize()
            awaiting_annex_title = False
            continue
        if first == GLOSSARY_HEADING:
            if block == BODY:
                block, block_title = GLOSSARY, GLOSSARY
            glossary, section = True, GLOSSARY
            continue

        m = RE_ITEM.match(first)
        if (standard, block) in WHOLE_SECTIONS:
            # A top-level upper-case heading starts an item that keeps everything under it.
            if m and "." not in m.group(1) and m.group(2).isupper():
                section = _sentence_case(m.group(2).rstrip(" ."))
                items.append(Item(standard, block, block_title, m.group(1), section, page,
                                  list(lines)))
            elif items and items[-1].block == block:
                items[-1].lines.extend(lines)
            continue
        if m and not glossary:
            number, text = m.group(1), m.group(2)
            key = _key(number)
            # A number that is not the next in sequence is a reference inside the text
            # ("conforme subitem 12.5.1.1 desta NR") or a list entry, not a new item.
            advances = _follows(key, last) or (key == last and last_was_title)
            if block == BODY and not number.startswith(f"{prefix}."):
                advances = False
            if advances:
                plain = RE_AMENDMENT.sub("", text).strip()
                single = len(lines) == 1 and not plain.endswith((";", ":"))
                child_next = re.match(rf"{re.escape(number)}\.1\.?\s", following)
                # A long first-level line is a title only when its first child comes next:
                # "11.1 Normas de segurança para operação de elevadores, ..." (116) is, NR-12
                # Anexo III 4 "As plataformas móveis devem ser estáveis, ..." (129) is not.
                is_title = (single and len(key) == title_level
                            and (len(plain) <= TITLE_MAX
                                 or (len(plain) <= LONG_TITLE_MAX and child_next)))
                # Same for subtitles: an item broken by a page right after its first line also
                # looks short and unpunctuated (NR-12 Anexo VIII 2.4.6).
                is_subtitle = (single and len(key) > title_level and child_next
                               and len(plain) <= SUBTITLE_MAX and not plain.endswith("."))
                last, last_was_title = key, is_title or is_subtitle
                if is_title:
                    section = top_section = _sentence_case(plain.rstrip(" ."))
                    continue
                if is_subtitle:
                    sub = _sentence_case(plain)
                    section = f"{top_section} > {sub}" if top_section else sub
                    continue
                items.append(Item(standard, block, block_title, number, section, page,
                                  [text, *lines[1:]]))
                continue

        if glossary:
            for line in lines:
                if block == GLOSSARY:  # numbered glossary: "1. Alta Tensão (AT): ..."
                    line = RE_GLOSSARY_NUMBER.sub("", line, count=1)
                t = RE_GLOSSARY_TERM.match(line)
                previous_closed = not items or items[-1].block != block \
                    or items[-1].lines[-1].rstrip().endswith((".", ")"))
                if t and previous_closed:
                    items.append(Item(standard, block, block_title, t.group(1).strip(),
                                      "Glossário", page, [line]))
                elif items and items[-1].block == block:
                    items[-1].lines[-1] = _join(items[-1].lines[-1], line)
            continue

        # Upper-case definitions before an annex's first item ("CESTO SUSPENSO: ...", NR-12
        # Anexo XII): one item per term, as in a glossary, so each gets its own vector.
        t = RE_GLOSSARY_TERM.match(first)
        if block != BODY and last == () and len(lines) == 1 and t and t.group(1).isupper():
            term = _sentence_case(t.group(1).strip())
            items.append(Item(standard, block, block_title, term, section, page,
                              [term + first[t.end(1):]]))
            continue

        # Continuation of the previous item (page break, caption, note, table). A sentence cut
        # by a page break ("... autorização dos" / "trabalhadores ...") is rejoined.
        if items and items[-1].block == block:
            previous = items[-1].lines
            if not previous[-1].endswith((".", ";", ":", ")")) and lines[0][:1].islower():
                previous[-1] = _join(previous[-1], lines[0])
                lines = lines[1:]
            previous.extend(lines)
        elif block != BODY and last == ():
            # Text before any numbered item of an annex: the annex is one unnumbered item.
            items.append(Item(standard, block, block_title, "", section, page, list(lines)))

    items = _split_definitions(items)
    kept = []
    for item in items:
        # Revoked with the text still printed: the item if its first line says so, else
        # only the revoked line (an alínea). ADR 0004: repealed wording is never indexed.
        if RE_REVOKED.search(item.lines[0]):
            print(f"  revoked, dropped: {item.ref}")
            continue
        lines = [line for line in item.lines if not RE_REVOKED.search(line)]
        if len(lines) < len(item.lines):
            print(f"  revoked lines dropped in {item.ref}: {len(item.lines) - len(lines)}")
        text = _table_rows("\n".join(lines))
        item.amendments = [a.strip(" ()\n") for a in RE_AMENDMENT.findall(text)]
        item.lines = RE_AMENDMENT.sub("", text).split("\n")
        kept.append(item)
    return kept


# NR-10 Anexo II: "≥1 e <3 0,22 1,22" (one cell per PDF line, joined into one paragraph) is a
# row of the table of radii: voltage range in kV, Rr and Rc in metres.
RE_RADII_ROW = re.compile(r"\s*([<≥]\s*\d+(?:\s*e\s*<\s*\d+)?)\s+(\d+,\d{2})\s+(\d+,\d{2})")
RE_RADII_HEADER = re.compile(r"Faixa de tensão Nominal da instalação elétrica em kV .*?em metros"
                             r" Rc - .*?em metros")
RE_DIAGRAM_LABELS = re.compile(r"^(?:(?:Rr|Rc|ZC|ZCP|ZR|PE|ZL|SI)\s*)+$")


def _table_rows(text: str) -> str:
    """One line per row of the NR-10 Anexo II table, with its header spelled out; drop the
    figure's floating labels ("Rr ZC Rc ZR PE ZL"). Text without that table is unchanged."""
    if not RE_RADII_ROW.search(text):
        return text
    text = RE_RADII_HEADER.sub(
        "Faixa de tensão nominal da instalação elétrica (kV); Rr: raio de delimitação entre "
        "zona de risco e zona controlada (m); Rc: raio de delimitação entre zona controlada e "
        "zona livre (m):", text)
    # Each row spelled out on its own: the chunker may split the table, and a part with
    # "Rr = 1,10 m" but not the header would not say what Rr is.
    text = RE_RADII_ROW.sub(lambda m: f"\nFaixa de tensão {m[1]} kV: raio da zona de risco "
                                      f"Rr = {m[2]} m; raio da zona controlada Rc = {m[3]} m",
                            text)
    return "\n".join(l for l in text.split("\n") if not RE_DIAGRAM_LABELS.match(l.strip()))


def _split_definitions(items: list[Item]) -> list[Item]:
    """One item per definition in a numbered definitions list ("Anexo XII:1:Berço").

    "1. Para fins deste Anexo, consideram-se as seguintes definições:" followed by terms is a
    single numbered item in the source, but each definition is its own unit of meaning (like
    the Anexo IV glossary). The number keeps the parent ("1:Berço") so the citation is still
    "Anexo XII, item 1". The opening sentence becomes the section title. Bullets ("• Liner/Cuba
    condutiva: ...") stay with their definition; figure captions are dropped (the figure is not
    extracted, and the caption would attach to whichever definition came last). Page is the
    list's first page: per-line pages are not tracked.
    """
    out = []
    for item in items:
        head, *rest = item.lines
        if not (head.rstrip().endswith("definições:")
                and sum(bool(RE_GLOSSARY_TERM.match(l)) for l in rest) >= 2):
            out.append(item)
            continue
        definitions: list[Item] = []
        for line in rest:
            if RE_FIGURE.match(line):
                continue
            t = RE_GLOSSARY_TERM.match(line)
            if t:
                definitions.append(Item(item.standard, item.block, item.block_title,
                                        f"{item.number}:{t.group(1).strip()}", "Definições",
                                        item.page, [line]))
            elif line.startswith("•") and definitions:
                definitions[-1].lines.append(line)
            elif definitions:  # a line wrapped across a page break
                definitions[-1].lines[-1] = _join(definitions[-1].lines[-1], line)
        out += definitions
    return out


def main(standards: list[str]) -> None:
    DATA_INTERIM.mkdir(parents=True, exist_ok=True)
    for standard in standards:
        items = extract(standard, DATA_RAW / f"{standard.lower()}.pdf")
        target = DATA_INTERIM / f"{standard.lower()}.jsonl"
        with target.open("w", encoding="utf-8") as f:
            for item in items:
                row = asdict(item) | {"ref": item.ref, "text": "\n".join(item.lines)}
                del row["lines"]
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        blocks: dict[str, int] = {}
        for item in items:
            blocks[item.block] = blocks.get(item.block, 0) + 1
        print(f"{standard}: {len(items)} items -> {target.name} | " +
              ", ".join(f"{b}={n}" for b, n in blocks.items()))


if __name__ == "__main__":
    main(sys.argv[1:] or ["NR-12"])
