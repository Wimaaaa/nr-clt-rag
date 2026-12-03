"""Extract the numbered items of an NR (MTE PDF) into data/interim/<nr>.jsonl.

Usage: python -m src.ingest.extract_nr NR-12 [NR-10 NR-11]

One JSONL line per item ("12.6.1", "Anexo VIII:1.1", "Anexo IV:Ação positiva",
"Anexo XII:1:Berço" for a definition inside a numbered item), with clean
text. Merging and splitting items is the chunker's job, not this step's.

How the PDF text is laid out:
- Every page starts with "Este texto não substitui o publicado no DOU".
- Items are separated by a blank line; alíneas a), b)... come on consecutive lines.
- First-level items of a block (12.6 in the body, "4." in an annex) with short text are
  section titles, not requirements.
- Annexes start at "ANEXO VIII da NR-12" + a title line, and restart the numbering.
"""
import json
import re
import sys
from dataclasses import asdict, dataclass, field

import pymupdf

from src.config import DATA_INTERIM, DATA_RAW

PAGE_HEADER = "Este texto não substitui o publicado no DOU"
RE_ANNEX = re.compile(r"^ANEXO\s+([IVXL]+)\s+da\s+NR-?\s?\d+", re.I)
RE_ITEM = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(\S.*)$", re.S)
RE_AMENDMENT = re.compile(
    r"\s*\((?:Alterad[oa]|Incluíd[oa]|Inserid[oa]|Revogad[oa]|Redação dada)[^)]*\)", re.S)
RE_GLOSSARY_TERM = re.compile(r"^([A-ZÁÉÍÓÚÂÊÔÃÕÇ][^:]{1,80}):\s")
RE_FIGURE = re.compile(r"^Figura\s+\d+\s*[:.–-]")
RE_LOGICAL_BREAK =re.compile(r"^(?:[a-z]\)|[IVXL]+\s*[-–]|•)")  # alínea, inciso, bullet
TITLE_MAX = 110  # characters; above this a first-level item is a requirement, not a title
BODY = "body"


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
        return self.number if self.block == BODY else f"{self.block}:{self.number}"


def _lines_with_page(pdf_path) -> list[tuple[int, str]]:
    doc = pymupdf.open(pdf_path)
    lines = []
    title_pending, title_idx = False, None
    for page_no, page in enumerate(doc, start=1):
        for line in page.get_text().splitlines():
            line = line.strip()
            if line == PAGE_HEADER:
                continue
            # The annex marker and the following title do not always have blank lines
            # around them; force each to be a paragraph of its own.
            if RE_ANNEX.match(line):
                lines += [(page_no, ""), (page_no, line), (page_no, "")]
                title_pending, title_idx = True, None
                continue
            if title_pending and line:
                if line.isupper():  # upper-case title, possibly over several lines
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
    return lines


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


def _key(number: str) -> tuple[int, ...]:
    return tuple(int(p) for p in number.split("."))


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
    section, last, last_was_title = "", (), False
    glossary = awaiting_annex_title = False

    for page, lines in paragraphs[start:]:
        first = lines[0]

        m = RE_ANNEX.match(first)
        if m:
            block = f"Anexo {m.group(1).upper()}"
            title_level, last, last_was_title = 1, (), False
            awaiting_annex_title = True
            continue
        if awaiting_annex_title:
            block_title = first
            glossary = "GLOSS" in block_title.upper()
            section = block_title.capitalize()
            awaiting_annex_title = False
            continue

        m = RE_ITEM.match(first)
        if m and not glossary:
            number, text = m.group(1), m.group(2)
            key = _key(number)
            # A number that does not move the sequence forward is a reference inside the
            # text ("conforme subitem 12.5.1.1 desta NR"), not a new item.
            advances = key > last or (key == last and last_was_title)
            if block == BODY and not number.startswith(f"{prefix}."):
                advances = False
            if advances:
                is_title = (len(key) == title_level and len(text) <= TITLE_MAX
                            and len(lines) == 1 and not text.rstrip().endswith((";", ":")))
                last, last_was_title = key, is_title
                if is_title:
                    section = text.rstrip(" .")
                    continue
                items.append(Item(standard, block, block_title, number, section, page,
                                  [text, *lines[1:]]))
                continue

        if glossary:
            for line in lines:
                t = RE_GLOSSARY_TERM.match(line)
                previous_closed = not items or items[-1].block != block \
                    or items[-1].lines[-1].rstrip().endswith((".", ")"))
                if t and previous_closed:
                    items.append(Item(standard, block, block_title, t.group(1).strip(),
                                      "Glossário", page, [line]))
                elif items and items[-1].block == block:
                    items[-1].lines[-1] = _join(items[-1].lines[-1], line)
            continue

        # Continuation of the previous item (page break, caption, note, table).
        if items and items[-1].block == block:
            items[-1].lines.extend(lines)

    items = _split_definitions(items)
    for item in items:
        text = "\n".join(item.lines)
        item.amendments = [a.strip(" ()\n") for a in RE_AMENDMENT.findall(text)]
        item.lines = RE_AMENDMENT.sub("", text).split("\n")
    return items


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
