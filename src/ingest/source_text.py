"""Raw text of the sources, independent of the extractors, and one word normalization.

Used by the extraction audit (scripts/audit_extraction.py) and by the external answer key
check (src/eval/external.py) to tell text the extractor lost from text that is not in the
source at all.

Only noise that no extractor should ever keep is dropped here: the NR page header and bare
page numbers at a page edge (the same rule as extract_nr). Everything else, including
amendment notes and revoked text, stays; callers decide what to ignore.
"""
import re
import unicodedata
from functools import lru_cache

import pymupdf

from src.config import DATA_RAW
from src.ingest.extract_clt import _html_blocks
from src.ingest.extract_nr import PAGE_HEADER, RE_PAGE_NUMBER, SYMBOLS


@lru_cache(maxsize=None)
def nr_lines(standard: str) -> tuple[tuple[int, str], ...]:
    """(page, line) for every non-empty line of an NR PDF, minus header and page numbers."""
    doc = pymupdf.open(DATA_RAW / f"{standard.lower()}.pdf")
    out = []
    for page_no, page in enumerate(doc, start=1):
        lines = [l.strip().translate(SYMBOLS) for l in page.get_text().splitlines()]
        filled = [i for i, l in enumerate(lines) if l]
        edges = {filled[0], filled[-1]} if filled else set()
        for i, line in enumerate(lines):
            if not line or line == PAGE_HEADER:
                continue
            if RE_PAGE_NUMBER.match(line) and i in edges and abs(int(line) - page_no) <= 1:
                continue
            out.append((page_no, line))
    return tuple(out)


@lru_cache(maxsize=None)
def clt_blocks(keep_struck: bool = False) -> tuple[str, ...]:
    """Text blocks of the CLT HTML (extract_clt's parsing), from "TÍTULO I" to the annexed
    tables, with annotations still in.

    With keep_struck=False, struck text (repealed wording, <strike> or CSS line-through) is
    removed, as extract_clt does; with True it stays, to tell a repealed quote from an
    invented one.
    """
    blocks = _html_blocks(keep_struck)
    start = next(i for i, t in enumerate(blocks) if t.upper() == "TÍTULO I")
    return tuple(blocks[start:])


# --- normalization -------------------------------------------------------------------------

_PUNCT = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "«": '"', "»": '"',
                        "–": "-", "—": "-", "‐": "-", "‑": "-", " ": " ", "º": "o",
                        "°": "o", "ª": "a"})
RE_WORD = re.compile(r"\w+(?:[-,./]\w+)*")
# Item numbers ("12.6.1", "1.", "10") are dropped: the extractor moves them to the ref.
RE_NUMBERING = re.compile(r"^\d+(?:\.\d+)*$")


def dehyphenate(text: str) -> str:
    """Rejoin a word hyphenated at a line end ("equipa-⏎mento"), as extract_nr._join does."""
    return re.sub(r"(\w)-\s*\n\s*(?=[a-zà-ú])", r"\1", text)


def normalize(text: str) -> str:
    """Case, accents, quotes, dashes and whitespace made uniform. Accents go: the CLT writes
    "CAPITULO VII" and the extractor "Capítulo VII", and a copied quote may lose them."""
    text = unicodedata.normalize("NFD", text.translate(SYMBOLS).translate(_PUNCT).lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


def words(text: str, keep_numbers: bool = False) -> list[str]:
    """Normalized word tokens; item numbers dropped unless keep_numbers.

    Hyphens inside a word are dropped too: a hyphen at a line end is either a split word
    ("equipa-⏎mento", rejoined without it) or a compound ("porta-⏎implementos"), and the two
    cannot be told apart from the text.
    """
    tokens = [t.replace("-", "") for t in RE_WORD.findall(normalize(dehyphenate(text)))]
    return tokens if keep_numbers else [t for t in tokens if not RE_NUMBERING.match(t)]
