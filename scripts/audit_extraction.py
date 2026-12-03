"""Audit the extracted items against their source: coverage, numbering, shape, annex map.

Usage: python -m scripts.audit_extraction [NR-10 NR-11 NR-12 CLT] [--save eval/audit.md]
       [--verbose]

Reads data/interim/<source>.jsonl and the raw files in data/raw/. No database, no model.
Nothing is fixed here: the report lists suspects for a person to check against the source.

Coverage (ADR 0012): the raw text and the extracted text are cut into normalized word
5-grams (shingles). A source word is covered when some shingle containing it appears in an
extracted item; an extracted word is backed when some shingle containing it appears in the
source. Runs of uncovered source words are lost text; runs of unbacked extracted words are
inserted text. Shingles ignore order, so moved text (a glossary term, a title kept in the
section path, a sentence rejoined across a page) is not reported; text that appears twice in
the source and once in the items is not caught (the numbering checks catch duplicated refs).

Known noise is classified and counted, not listed (--verbose lists it): the front matter
before the body, annex markers and publication blocks, revoked or repealed text, headings of
lapsed CLT text, the lead-in and figure captions of a definitions list, the floating labels
of the NR-10 Anexo II figure, and tables the extractor rebuilt row by row (checked: every
number in a rebuilt row is on the source page). Shape suspects the source prints the same
way (no final period, lower-case start, upper case) are counted as "as printed".
"""
import argparse
import json
import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path

from src.config import DATA_INTERIM
from src.ingest import extract_clt
from src.ingest.extract_nr import RE_AMENDMENT, RE_ANNEX, RE_VERB
from src.ingest.source_text import clt_blocks, nr_lines, words

INTERIM = DATA_INTERIM  # --interim points the audit at a copy of the extraction

N = 5            # shingle length, in words
MIN_RUN = 3      # shorter runs of lost or inserted words are not reported
SNIPPET = 160    # characters of a run shown in the report
LIMIT = 40       # rows listed per check
NRS = ("NR-10", "NR-11", "NR-12")
PUBLICATION = re.compile(
    r"^(?:anexo|da|de|do|n|o|n\.o|nr-?\d+|[ivxl]+|criado|publicacao|d\.o\.u|redacao|dada|pela|"
    r"alteracoes/atualizacoes|portaria|mtb|mte|mtps|sit|ssst|ssmt|seprt|mtp|janeiro|fevereiro|"
    r"marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|[\d./]+)$")
DIAGRAM_LABELS = re.compile(r"^(?:rr|rc|zc|zcp|zr|pe|zl|si|anexo|[ivxl]+)$")
RE_PRIVATE_USE = re.compile(r"[\ue000-\uf8ff]")
RE_UPPER_RUN = re.compile(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,}(?:[\s,/-]+[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,}){3,}\b")
RE_SPLIT_WORD = re.compile(r"\b[a-zà-ú]{2,}- (?!e\b|ou\b|a\b)[a-zà-ú]{2,}")
RE_NUMBER_LINE = re.compile(r"^\d{1,2}(?:\.\d+)+\.?\s")
RE_FINAL = re.compile(r"[.;:!?)\"”]$")
RE_ITEM_NUMBER = re.compile(r"^(?:([A-Z])\.)?(\d+(?:\.\d+)*)$")
# A table flattened in reading order: five or more values or X marks in a row
# ("≤ 14 > 14 ≤ 20 > 20 ≤ 30 0 80 130", "X X X X X"). Coverage cannot see it: the words are
# all there, in the source's own order.
RE_FLAT_TABLE = re.compile(r"(?:(?:[≤≥<>]\s*)?(?:\d+(?:,\d+)?|X)\s+){5,}")


# --- coverage ------------------------------------------------------------------------------

class Stream:
    """Word tokens of a source, with the page (or block) of each and flagged positions."""

    def __init__(self):
        self.tokens: list[str] = []
        self.where: list[int] = []
        self.repealed: set[int] = set()  # token positions in revoked or repealed text

    def add(self, text: str, where: int, repealed: bool = False):
        for t in words(text):
            if repealed:
                self.repealed.add(len(self.tokens))
            self.tokens.append(t)
            self.where.append(where)


def _grams(tokens: list[str], n: int):
    for s in range(len(tokens) - n + 1):
        yield s, tuple(tokens[s:s + n])


def coverage(raw: Stream, segments: list[tuple[str, list[str]]]):
    """(owner ref of each raw token or None, [(ref, unbacked run)]).

    segments: (ref, tokens) of extracted text; a segment shorter than N is matched whole.
    """
    ext: dict[tuple, str] = {}
    short_lengths = set()
    for ref, toks in segments:
        if len(toks) >= N:
            for _, g in _grams(toks, N):
                ext.setdefault(g, ref)
        elif toks:
            ext.setdefault(tuple(toks), ref)
            short_lengths.add(len(toks))
    owner: list[str | None] = [None] * len(raw.tokens)
    for n in {N} | short_lengths:
        for s, g in _grams(raw.tokens, n):
            ref = ext.get(g)
            if ref is not None:
                for i in range(s, s + n):
                    owner[i] = owner[i] or ref

    raw_grams = {n: {g for _, g in _grams(raw.tokens, n)} for n in {N} | short_lengths}
    inserted = []
    for ref, toks in segments:
        n = min(N, len(toks))
        if not n:
            continue
        backed = [False] * len(toks)
        for s, g in _grams(toks, n):
            if g in raw_grams.get(n, ()):
                for i in range(s, s + n):
                    backed[i] = True
        for i, j in _runs([not b for b in backed]):
            inserted.append((ref, toks[i:j]))
    return owner, inserted


def _runs(flags: list[bool]):
    """(start, end) of each maximal run of True values at least MIN_RUN long."""
    i = 0
    while i < len(flags):
        if flags[i]:
            j = i
            while j < len(flags) and flags[j]:
                j += 1
            if j - i >= MIN_RUN:
                yield i, j
            i = j
        else:
            i += 1


def _neighbours(owner, i, j):
    before = next((owner[k] for k in range(i - 1, -1, -1) if owner[k]), "-")
    after = next((owner[k] for k in range(j, len(owner)) if owner[k]), "-")
    return before, after


def _snippet(tokens):
    text = " ".join(tokens)
    return text if len(text) <= SNIPPET else text[:SNIPPET] + " ..."


# --- NR ------------------------------------------------------------------------------------

def _nr_raw(standard: str):
    """Raw stream of an NR, the block of each raw line, and the first body token.

    Amendment notes are left out of the stream; a revoked item (from its number to its
    "(Revogado ...)" note) is flagged as repealed.
    """
    lines = list(nr_lines(standard))
    # a word hyphenated at a line end goes whole onto the first line ("equipa-" / "mento")
    for k in range(len(lines) - 1):
        (p, a), (q, b) = lines[k], lines[k + 1]
        if a.endswith("-") and b[:1].islower():
            head, _, rest = b.partition(" ")
            lines[k], lines[k + 1] = (p, a[:-1] + head), (q, rest or " ")
    prefix = standard.split("-")[1].lstrip("0")
    first_item = next(i for i, (_, l) in enumerate(lines) if l.startswith(f"{prefix}.1.1 "))
    body_line = max(i for i in range(first_item) if re.match(rf"^{prefix}\.1\.?\s", lines[i][1]))

    text, offsets = "", []
    for _, line in lines:
        offsets.append(len(text))
        text += line + "\n"

    # revoked spans: from the line that starts the item or alínea to the end of the note
    revoked = []
    for m in RE_AMENDMENT.finditer(text):
        if "Revogad" in m.group():
            k = bisect_right(offsets, m.start()) - 1
            while k > 0 and not re.match(r"^(?:\d+(?:\.\d+)*\.?|[a-z]\))\s", lines[k][1]):
                k -= 1
            revoked.append((offsets[k], m.end()))

    raw, pos, body_token = Stream(), 0, None

    def add(start, end):
        nonlocal body_token
        for k in range(bisect_right(offsets, start) - 1, len(lines)):
            a, b = max(start, offsets[k]), min(end, offsets[k] + len(lines[k][1]) + 1)
            if a >= end:
                break
            if body_token is None and offsets[k] >= offsets[body_line]:
                body_token = len(raw.tokens)
            raw.add(text[a:b], lines[k][0], any(s <= a < e for s, e in revoked))

    for m in RE_AMENDMENT.finditer(text):
        add(pos, m.start())
        pos = m.end()
    add(pos, len(text))

    blocks, block = [], "body"
    for _, line in lines:
        m = RE_ANNEX.match(line)
        if m:
            block = f"Anexo {(m.group(1) or m.group(2)).upper()}"
        blocks.append(block)
    return raw, body_token, lines, blocks


def _page_words(raw: Stream, pages) -> set[str]:
    return {t for t, p in zip(raw.tokens, raw.where) if p in pages}


def _nr_lost_noise(standard, raw, i, j, body_token, items_by_ref, owner) -> str | None:
    toks = raw.tokens[i:j]
    if j <= body_token:
        return "front matter"
    if sum(k in raw.repealed for k in range(i, j)) * 2 >= j - i:
        return "revoked"
    if all(PUBLICATION.match(t) for t in toks):
        return "annex marker or publication block"
    if standard == "NR-10" and all(DIAGRAM_LABELS.match(t) for t in toks):
        return "figure labels (dropped by _table_rows)"
    if toks[:5] == ["para", "fins", "deste", "anexo", "consideramse"]:
        return "definitions lead-in (section 'Definições')"
    if toks[0] == "figura":
        return "figure caption in a definitions list"
    # a table the extractor rebuilt: every number and nearly every word is in the
    # neighbouring item, in another order (the NR-10 header says "(m)" for "em metros")
    near = set()
    for ref in _neighbours(owner, i, j):
        if ref in items_by_ref:
            near |= set(words(items_by_ref[ref]["text"]))
    missing = set(toks) - near
    if near and not any(re.search(r"\d", t) for t in missing) and len(missing) <= 2:
        return "reordered (table rebuilt row by row)"
    return None


def audit_nr(standard: str, verbose: bool) -> list[str]:
    items = [json.loads(l) for l in (INTERIM / f"{standard.lower()}.jsonl")
             .open(encoding="utf-8")]
    by_ref = {i["ref"]: i for i in items}
    raw, body_token, lines, line_blocks = _nr_raw(standard)
    out = [f"## {standard}", "",
           f"{len(items)} items; " + ", ".join(f"{b}={n}" for b, n in
                                                Counter(i["block"] for i in items).items()), ""]

    segments, titles = [], set()
    for it in items:
        segments.append((it["ref"], words(it["text"])))
        for t in (it["section_title"], it["block_title"]):
            titles |= set(t.split(" > "))
    segments += [(f"(title) {t[:40]}", words(t)) for t in sorted(titles)]
    owner, inserted = coverage(raw, segments)

    lost, noise, examples = [], Counter(), defaultdict(list)
    for i, j in _runs([o is None for o in owner]):
        kind = _nr_lost_noise(standard, raw, i, j, body_token, by_ref, owner)
        if kind:
            noise[kind] += j - i
            examples[kind].append(f"p. {raw.where[i]}: {_snippet(raw.tokens[i:j])}")
        else:
            lost.append(f"p. {raw.where[i]}, {j - i} words, between "
                        f"{' and '.join(_neighbours(owner, i, j))}: {_snippet(raw.tokens[i:j])}")
    added, rebuilt = [], 0
    for ref, toks in inserted:
        it = by_ref.get(ref)
        pages = range(it["page"], it["page"] + 3) if it else range(0)
        numbers = [t for t in toks if re.search(r"\d", t)]
        if it and numbers and set(numbers) <= _page_words(raw, pages):
            rebuilt += 1
            examples["rebuilt table rows (numbers checked)"].append(f"{ref}: {_snippet(toks)}")
        elif it and not numbers and re.search(r"(?m)^(?:quadro|faixa de tensão)", it["text"], re.I):
            rebuilt += 1
            examples["rebuilt table rows (numbers checked)"].append(f"{ref}: {_snippet(toks)}")
        else:
            added.append(f"{ref}: {_snippet(toks)}")

    body_words = len(owner) - body_token
    covered = sum(o is not None for o in owner[body_token:])
    out += ["### Coverage", "",
            f"Body and annexes: {covered} of {body_words} source words in some item "
            f"({covered / max(1, body_words):.2%}). Lost words classified as noise: "
            + (", ".join(f"{k} {v}" for k, v in noise.items()) or "none")
            + f". Inserted runs in rebuilt tables, numbers found on the source page: {rebuilt}.",
            ""]
    if verbose:
        out += [f"- noise, {k}: {e}" for k, ex in examples.items() for e in ex] + [""]
    out += _list("Lost text (in the source, in no item)", lost)
    out += _list("Inserted text (in an item, not in the source)", added)
    out += _nr_numbering(items, lines, line_blocks)
    out += _nr_shape(items, lines, verbose)
    out += _nr_annexes(items, lines)
    return out


def _source_paragraph(lines, line_blocks, block, number) -> str | None:
    """Source text from a line starting with `number` in `block` up to the next numbered
    line, or None when no line starts with it."""
    pattern = re.compile(rf"^{re.escape(number)}\.?(?:\s|$)")
    for k, ((_, line), b) in enumerate(zip(lines, line_blocks)):
        if b == block and pattern.match(line):
            text = line
            for _, nxt in lines[k + 1:k + 8]:
                if re.match(r"^\d+(?:\.\d+)*\.?\s", nxt):
                    break
                text += " " + nxt
            return text
    return None


def _nr_numbering(items, lines, line_blocks) -> list[str]:
    groups = defaultdict(list)  # (block, lettered part) -> numeric keys
    for it in items:
        m = RE_ITEM_NUMBER.match(it["number"])
        if m:
            groups[it["block"], m.group(1) or ""].append(tuple(map(int, m.group(2).split("."))))
    gaps, noise = [], Counter()
    for (block, part), keys in groups.items():
        known = {k[:n] for k in keys for n in range(1, len(k) + 1)}
        for k in keys:
            if k[-1] > 1 and k[:-1] + (k[-1] - 1,) not in known:
                missing = ".".join(map(str, k[:-1] + (k[-1] - 1,)))
                para = _source_paragraph(lines, line_blocks, block, missing)
                if para is None:
                    noise["number not in the source either"] += 1
                elif re.search(r"Revogad", para):
                    noise["revoked in the source"] += 1
                else:
                    gaps.append(f"{block} {part + '.' if part else ''}{missing} (before "
                                f"{'.'.join(map(str, k))}): source has \"{para[:120]}\"")
    refs = Counter(i["ref"] for i in items)
    out = ["### Numbering", "",
           "Gaps explained by the source: "
           + (", ".join(f"{v} {k}" for k, v in noise.items()) or "none") + ".", ""]
    out += _list("Gaps with the missing number in the source", gaps)
    out += _list("Duplicate refs", [f"{r} x{n}" for r, n in refs.items() if n > 1])
    out += _list("Empty items", [i["ref"] for i in items if not i["text"].strip()])
    out += _list("Item numbers at the start of a line inside an item (missed item?)",
                 [f"{i['ref']}: {l[:100]}" for i in items for l in i["text"].split("\n")[1:]
                  if RE_NUMBER_LINE.match(l)])
    return out


def _as_printed(fragment: str, source: str, where: str) -> bool:
    """Whether the source prints `fragment` the same way: followed by no punctuation
    (where="end"), or at all (where="any")."""
    fragment = re.sub(r"\s+", " ", fragment).strip()
    ends = [m.end() for m in re.finditer(re.escape(fragment), source)]
    if where == "end":  # the same words may be printed elsewhere with a period
        return any(not re.match(r"\s*[.;:!?)]", source[k:]) for k in ends)
    return bool(ends)


def _nr_shape(items, lines, verbose) -> list[str]:
    source = re.sub(r"\s+", " ", " ".join(l for _, l in lines))
    printed = Counter()
    unpunctuated, lower, upper = [], [], []
    for i in items:
        text = i["text"].rstrip()
        if not RE_FINAL.search(text):
            last = text.split("\n")[-1]
            if re.match(r"^quadro\s", last, re.I):
                printed["table row (rebuilt)"] += 1
            elif _as_printed(last[-50:], source, "end"):
                printed["no final punctuation"] += 1
            else:
                unpunctuated.append(f"{i['ref']}: ...{text[-80:]!r}")
        if text[:1].islower() and not re.match(r"^[a-z]\)", text):
            if _as_printed(text[:50].split("\n")[0], source, "any"):
                printed["lower-case start"] += 1
            else:
                lower.append(f"{i['ref']}: {text[:80]!r}")
        for m in RE_UPPER_RUN.finditer(i["text"]):
            if _as_printed(m.group(), source, "any"):
                printed["upper case"] += 1
            else:
                upper.append(f"{i['ref']}: {m.group()[:80]}")
    out = ["### Shape", "",
           "As printed in the source: "
           + (", ".join(f"{k} {v}" for k, v in printed.items()) or "none") + ".", ""]
    out += _list("Items without final punctuation (cut sentence?)", unpunctuated)
    out += _list("Items starting in lower case", lower)
    out += _list("Runs of upper case not in the source", upper)
    out += _list("Private-use glyphs", [i["ref"] for i in items if RE_PRIVATE_USE.search(i["text"])])
    out += _list("Possible flattened table (5+ values or X marks in a row)",
                 [f"{i['ref']}: {m.group()[:80]}" for i in items
                  for m in [RE_FLAT_TABLE.search(i["text"] + " ")] if m])
    refs = {i["ref"] for i in items}
    out += _list("Short one-line items with children (subtitle kept as item?)",
                 [f"{i['ref']}: {i['text']!r}" for i in items
                  if len(i["text"]) <= 80 and "\n" not in i["text"]
                  and not i["text"].endswith(":") and not RE_VERB.search(i["text"])
                  and any(r.startswith(i["ref"] + ".") for r in refs)])
    out += _list("Bare numbers alone on a line",
                 [f"{i['ref']}: {l}" for i in items for l in i["text"].split("\n")
                  if re.fullmatch(r"\d+", l.strip())])
    out += _list("Words split by a hyphen", [f"{i['ref']}: {m.group()}" for i in items
                                             for m in RE_SPLIT_WORD.finditer(i["text"])])
    by_block = defaultdict(list)
    for it in items:
        by_block[it["block"]].append(it)
    out += ["Largest and smallest item per block (characters):", ""]
    for block, its in by_block.items():
        big = max(its, key=lambda i: len(i["text"]))
        small = min(its, key=lambda i: len(i["text"]))
        out.append(f"- {block}: largest {big['ref']} ({len(big['text'])}), smallest "
                   f"{small['ref']} ({len(small['text'])}: {small['text'][:60]!r})")
    return out + [""]


def _nr_annexes(items, lines) -> list[str]:
    in_pdf = defaultdict(set)
    for page, line in lines:
        m = re.match(r"^ANEXO\s+([IVXL]+)\b", line, re.I)
        if m:
            in_pdf[f"Anexo {m.group(1).upper()}"].add(page)
    blocks = {i["block"] for i in items} - {"body", "Glossário"}
    rows = []
    for a in sorted(set(in_pdf) | blocks, key=_roman_key):
        state = "ok" if a in in_pdf and a in blocks else (
            "IN THE PDF, NOT EXTRACTED" if a in in_pdf else "EXTRACTED, NOT IN THE PDF")
        rows.append(f"{a}: {state} (pages {sorted(in_pdf.get(a, []))[:4]})")
    return ["### Annex map", "", "; ".join(rows) + ".", ""]


def _roman_key(name):
    values = {"I": 1, "V": 5, "X": 10, "L": 50}
    r = name.split()[-1]
    return sum(-values[a] if b in values and values[b] > values[a] else values[a]
               for a, b in zip(r, r[1:] + " "))


# --- CLT -----------------------------------------------------------------------------------

RE_REPEAL_NOTE = re.compile(r"^(?:Revogad|VETAD|Vetad|Suprimid|Vigência encerrada)", re.I)


def audit_clt(verbose: bool) -> list[str]:
    arts = [json.loads(l) for l in (INTERIM / "clt.jsonl").open(encoding="utf-8")]
    blocks = clt_blocks()
    cleaned = [extract_clt._clean(b) for b in blocks]
    raw = Stream()
    for b, (text, _) in enumerate(cleaned):
        raw.add(text.replace(extract_clt.LAPSED, " "), b)
    # repealed text: a block with a repeal note, or a division heading whose note comes in
    # one of the next two blocks ("SEÇÃO IV" / "DA COMPETÊNCIA ..." / "(Suprimido ...)")
    noted = [any(RE_REPEAL_NOTE.match(n) for n in notes) for _, notes in cleaned]
    repealed = {b for b, (text, _) in enumerate(cleaned)
                if noted[b] or ((text.isupper() or extract_clt.RE_DIVISION.match(text))
                                and any(noted[b + 1:b + 3]))}
    lapsed = {b for b, (text, _) in enumerate(cleaned) if text.strip() == extract_clt.LAPSED}

    segments, titles = [], set()
    for a in arts:
        for p in a["provisions"]:
            segments.append((p["ref"], words(p["text"])))
        titles |= {a["title"], a["chapter"], a["section"], a["heading"]}
    segments += [(f"(title) {t[:40]}", words(t)) for t in sorted(titles) if t]
    owner, inserted = coverage(raw, segments)

    lost, noise, examples = [], Counter(), defaultdict(list)
    for i, j in _runs([o is None for o in owner]):
        toks, bs = raw.tokens[i:j], sorted(set(raw.where[i:j]))
        nxt = next((k for k in range(bs[-1] + 1, len(cleaned)) if cleaned[k][0].strip()), None)
        if set(bs) & repealed:
            kind = "repealed, vetoed or suppressed"
        elif nxt in lapsed:
            kind = "heading of lapsed text (Vigência encerrada)"
        elif len(toks) <= 4 and toks[0] in ("art", "arts"):
            kind = "label of a repealed article"
        elif len(toks) <= 4 and toks[-1] in ("revogado", "revogada", "vetado", "vetada"):
            kind = "provision that only says 'Revogado.'"
        else:
            lost.append(f"block {bs[0]}, {j - i} words, between "
                        f"{' and '.join(_neighbours(owner, i, j))}: {_snippet(toks)}")
            continue
        noise[kind] += j - i
        examples[kind].append(f"block {bs[0]}: {_snippet(toks)}")
    covered = sum(o is not None for o in owner)
    out = ["## CLT", "", f"{len(arts)} articles, "
           f"{sum(len(a['provisions']) for a in arts)} provisions.", "", "### Coverage", "",
           f"{covered} of {len(owner)} source words (struck text and annotations removed) in "
           f"some provision ({covered / len(owner):.2%}). Lost words classified as noise: "
           + (", ".join(f"{k} {v}" for k, v in noise.items()) or "none") + ".", ""]
    if verbose:
        out += [f"- noise, {k}: {e}" for k, ex in examples.items() for e in ex] + [""]
    out += _list("Lost text (in the source, in no provision)", lost)
    out += _list("Inserted text (in a provision, not in the source)",
                 [f"{r}: {_snippet(t)}" for r, t in inserted])

    numbers = sorted({int(a["number"].split("-")[0]) for a in arts})
    held = set(numbers)
    in_force = {}
    for text in blocks:
        m = extract_clt.RE_ARTICLE.match(text)
        if m:
            body, _ = extract_clt._clean(m.group(3))
            if re.search(r"[^\W\d_]{3}", body):
                in_force.setdefault(int(m.group(1)), body[:100])
    missing = [n for n in range(numbers[0], numbers[-1] + 1) if n not in held]
    gaps = [f"art. {n}: source has \"{in_force[n]}\"" for n in missing if n in in_force]
    dup = [(a["ref"], r) for a in arts
           for r, n in Counter(p["ref"] for p in a["provisions"]).items() if n > 1]
    out += ["### Numbering", "",
            f"Article numbers missing: {len(missing)}; {len(missing) - len(gaps)} with no text "
            "in force in the source (repealed).", ""]
    out += _list("Missing articles with text in force in the source", gaps)
    out += _list("Duplicate provision refs", [f"{a}: {r}" for a, r in dup])
    out += _list("'Art.' at the start of a line inside a provision",
                 [p["ref"] for a in arts for p in a["provisions"]
                  if any(l.startswith("Art. ") for l in p["text"].split("\n")[1:])])
    out += _list("Provisions that only say they were repealed",
                 [p["ref"] for a in arts for p in a["provisions"]
                  if extract_clt.RE_BARE_REPEAL.fullmatch(
                      re.sub(r"^(Parágrafo único\.|§ [\dº\-A-Z]+|Art\. [\dº\-A-Z]+\.)", "",
                             p["text"]))])

    source = " ".join(t for t, _ in cleaned)
    printed, open_lines = 0, []
    for a in arts:
        for p in a["provisions"]:
            for l in p["text"].split("\n"):
                if not re.search(r"([.;:!?)\"”]|; e|; ou)$", l):
                    if _as_printed(l[-50:], source, "end"):
                        printed += 1
                    else:
                        open_lines.append(f"{p['ref']}: ...{l[-70:]!r}")
    out += ["### Shape", "", f"Lines without final punctuation as printed in the source: "
            f"{printed}.", ""]
    out += _list("Lines without final punctuation, not as printed", open_lines)
    out += _list("Provisions starting in lower case",
                 [p["ref"] for a in arts for p in a["provisions"] if p["text"][:1].islower()])
    out += _list("Private-use glyphs", [p["ref"] for a in arts for p in a["provisions"]
                                        if RE_PRIVATE_USE.search(p["text"])])
    big = max(((p["ref"], len(p["text"])) for a in arts for p in a["provisions"]),
              key=lambda x: x[1])
    small = min(((p["ref"], len(p["text"]), p["text"]) for a in arts for p in a["provisions"]),
                key=lambda x: x[1])
    out += [f"Largest provision {big[0]} ({big[1]}); smallest {small[0]} ({small[1]}: "
            f"{small[2]!r}).", ""]
    return out


# --- report --------------------------------------------------------------------------------

def _list(title: str, rows: list[str]) -> list[str]:
    if not rows:
        return [f"{title}: none.", ""]
    out = [f"{title}: {len(rows)}", ""] + [f"- {r}" for r in rows[:LIMIT]]
    if len(rows) > LIMIT:
        out.append(f"- ... {len(rows) - LIMIT} more")
    return out + [""]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("sources", nargs="*", default=[*NRS, "CLT"])
    p.add_argument("--save", help="write the report to this markdown file")
    p.add_argument("--verbose", action="store_true", help="list the noise too")
    p.add_argument("--interim", help="directory with the extracted .jsonl files to audit "
                                     "(default data/interim), e.g. a copy taken before a change")
    a = p.parse_args()
    if a.interim:
        global INTERIM
        INTERIM = Path(a.interim)
    out = ["# Extraction audit", "",
           "Generated by `python -m scripts.audit_extraction`. Suspects to check against the "
           "source; nothing is fixed automatically. Method and noise classes: ADR 0012.", ""]
    for s in a.sources:
        out += audit_clt(a.verbose) if s.upper() == "CLT" else audit_nr(s.upper(), a.verbose)
    text = "\n".join(out)
    print(text)
    if a.save:
        Path(a.save).write_text(text + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.exit(main())
