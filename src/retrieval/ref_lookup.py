"""Exact-reference shortcut: a question naming "art. 482" or "item 12.6.1" fetches those chunks.

The question's references are normalized to the format of metadata.refs ("art. 1º",
"art. 59-A, § 2º", "12.6.1", "Anexo VIII:2.7") and matched by equality against that list,
never by string prefix: "art. 59" must not bring "art. 590".

Usage: python -m src.retrieval.ref_lookup "question" [--strategy fixed] [--sources CLT]
"""
import argparse
import re
from dataclasses import dataclass

from src.retrieval.vector_search import Result, connect


@dataclass(frozen=True)
class RefQuery:
    refs: tuple[str, ...]           # candidates, most specific first; the first that exists wins
    sources: tuple[str, ...] | None  # None: any source
    descendants: bool = False       # if no candidate exists, return children ("12.6" -> "12.6.%")


ORD = r"(?:º|°|o(?![a-zà-ú]))?"     # ordinal mark: 1º, 1°, 1o
# A letter suffix only with the hyphen attached: "art. 59-A" is 59-A, "art. 59 - A empresa" is 59.
ARTICLE = re.compile(rf"\bart(?:igo)?s?\.?\s*(\d{{1,4}}){ORD}(?:-([A-Za-z])\b)?(?![\d.]\d)",
                     re.IGNORECASE)
PARAGRAPH = rf"(?:§|par[áa]grafo)\s*(\d{{1,2}}|[úu]nico){ORD}(?:-([A-Z])\b)?"
# Used with .match(text, pos): already anchored at pos ("^" would mean the string's start).
PARAGRAPH_AFTER = re.compile(rf"\s*,?\s*{PARAGRAPH}", re.IGNORECASE)
PARAGRAPH_BEFORE = re.compile(rf"{PARAGRAPH}\s*,?\s*d[oa]\s*$", re.IGNORECASE)
ANNEX = re.compile(r"\banexo\s+([IVXL]+)\b", re.IGNORECASE)
ANNEX_ITEM_AFTER = re.compile(r"\s*,?\s*(?:item|subitem)?\s*(\d{1,2}(?:\.\d{1,3})*)\b",
                              re.IGNORECASE)
ANNEX_ITEM_BEFORE = re.compile(r"\b(\d{1,2}(?:\.\d{1,3})*)\s*,?\s*d[oa]\s*$")
# Not money or decimals: "R$ 1.500,00" is not item 1.500 of NR-01.
NR_ITEM = re.compile(r"(?<![\d.$])(?<!\$ )(\d{1,2})((?:\.\d{1,3}){1,6})(?!\d|,\d)")
NR_NAMED = re.compile(r"\bNR[\s-]*(\d{1,2})\b", re.IGNORECASE)


def _ordinal(n: str) -> str:
    return f"{int(n)}º" if int(n) < 10 else str(int(n))


def _article(m: re.Match) -> str:
    return f"art. {_ordinal(m[1])}" + (f"-{m[2].upper()}" if m[2] else "")


def _paragraph(m: re.Match) -> str:
    if m[1].lower() in ("único", "unico"):
        return "parágrafo único"
    return f"§ {_ordinal(m[1])}" + (f"-{m[2].upper()}" if m[2] else "")


def parse_refs(question: str) -> list[RefQuery]:
    """References named in the question, in order of appearance."""
    found: list[tuple[int, RefQuery]] = []
    spans: list[tuple[int, int]] = []  # text already consumed (annex items are not body items)

    for m in ARTICLE.finditer(question):
        art = _article(m)
        p = (PARAGRAPH_AFTER.match(question, m.end())
             or PARAGRAPH_BEFORE.search(question, 0, m.start()))
        refs = (f"{art}, {_paragraph(p)}", art) if p else (art,)
        found.append((m.start(), RefQuery(refs, ("CLT",))))
        spans.append(m.span())

    named = [f"NR-{int(n):02d}" for n in NR_NAMED.findall(question)]
    for m in ANNEX.finditer(question):
        annex = f"Anexo {m[1].upper()}"
        item = (ANNEX_ITEM_AFTER.match(question, m.end())
                or ANNEX_ITEM_BEFORE.search(question, 0, m.start()))
        sources = tuple(named) or None
        if item:
            found.append((m.start(), RefQuery((f"{annex}:{item[1]}",), sources, True)))
            spans.append(item.span())
        else:
            found.append((m.start(), RefQuery((annex,), sources, True)))

    for m in NR_ITEM.finditer(question):
        if any(a <= m.start() < b for a, b in spans):
            continue
        # The first number of an NR item is the NR itself: 12.6.1 belongs to NR-12.
        found.append((m.start(), RefQuery((m[1] + m[2],), (f"NR-{int(m[1]):02d}",), True)))

    seen, out = set(), []
    for _, rq in sorted(found, key=lambda x: x[0]):
        if rq not in seen:
            seen.add(rq)
            out.append(rq)
    return out


_COLUMNS = "id, source, ref, metadata->'refs', hierarchy, content, 1.0"


def lookup(conn, rq: RefQuery, strategy: str = "structural",
           sources: list[str] | None = None, limit: int = 5) -> list[Result]:
    """Chunks containing the first candidate ref that exists, in document order."""
    # The ref's own source (art. -> CLT, 12.x -> NR-12) intersected with the caller's filter.
    allowed = set(rq.sources or sources or [])
    if rq.sources and sources:
        allowed &= set(sources)
        if not allowed:
            return []  # e.g. "art. 59" with --sources NR-12
    where, extra = "", []
    if allowed:
        where, extra = "and source = any(%s)", [sorted(allowed)]
    for ref in rq.refs:
        rows = conn.execute(
            f"""select {_COLUMNS} from chunks
                where strategy = %s and metadata->'refs' ? %s {where}
                order by source, position limit {int(limit)}""",
            [strategy, ref, *extra]).fetchall()
        if rows:
            return [Result(*row) for row in rows]
    if rq.descendants:
        # "12.6" is a section heading with no chunk of its own; its items are "12.6.x".
        # An annex's items are "Anexo XII:x"; a definitions item's are "Anexo XII:1:<term>".
        ref = rq.refs[-1]
        if not ref.startswith("Anexo"):
            patterns = [ref + ".%"]
        elif ":" not in ref:
            patterns = [ref + ":%"]
        else:
            patterns = [ref + ".%", ref + ":%"]
        rows = conn.execute(
            f"""select {_COLUMNS} from chunks
                where strategy = %s {where} and exists (
                    select 1 from jsonb_array_elements_text(metadata->'refs') r
                    where r like any(%s))
                order by source, position limit {int(limit)}""",
            [strategy, *extra, patterns]).fetchall()
        return [Result(*row) for row in rows]
    return []


RE_CLT_ARTICLE = re.compile(r"^art\. (\d+)º?(?:-([A-Z]))?")
RE_NR_NUMBER = re.compile(r"^(?:(Anexo [IVXL]+):)?(\d+(?:\.\d+)*)$")


def citing(conn, source: str, ref: str, strategy: str = "structural",
           limit: int = 10) -> list[tuple[str, str]]:
    """Chunks whose text mentions `ref` ("art. 29-A ... do art. 29 desta Consolidação"):
    the reverse of following a reference, computed by regex at query time.

    Only CLT articles and numbered NR items; an annex item ("2.7 deste Anexo") is searched
    within its own annex. Returns (source, chunk ref), the item's own chunks excluded.
    """
    m = RE_CLT_ARTICLE.match(ref) if source == "CLT" else None
    n = RE_NR_NUMBER.match(ref) if source != "CLT" else None
    if m:
        target = f"art. {m[1]}" + ("º" if int(m[1]) < 10 else "") + (f"-{m[2]}" if m[2] else "")
        suffix = f"-{m[2]}" if m[2] else ""
        # "art. 29" must not match "art. 290", "art. 29-B" or "art. 29.1"
        pattern = rf"\mart(igo)?s?\.?\s*{m[1]}[º°o]?{suffix}(?![0-9]|[º°o]?-[A-Z]|\.[0-9])"
        block = None
    elif n:
        target, block = ref, n[1]
        pattern = r"(?<![0-9.])" + n[2].replace(".", r"\.") + r"(?![0-9]|\.[0-9])"
    else:
        return []
    where, params = "", [strategy, source, pattern, target, target + ".%", target + ":%"]
    if block:
        where, params = "and metadata->>'block' = %s", [*params, block]
    rows = conn.execute(
        f"""select source, ref from chunks
            where strategy = %s and source = %s and content ~* %s
              and not exists (select 1 from jsonb_array_elements_text(metadata->'refs') r
                              where r = %s or r like %s or r like %s)
              {where}
            order by position limit {int(limit)}""", params).fetchall()
    return list(dict.fromkeys((s, r) for s, r in rows if r))


def search_refs(conn, question: str, strategy: str = "structural",
                sources: list[str] | None = None, limit: int = 5) -> list[Result]:
    out: list[Result] = []
    for rq in parse_refs(question):
        for r in lookup(conn, rq, strategy, sources, limit):
            if all(r.id != o.id for o in out):
                out.append(r)
    return out[:limit]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("question")
    p.add_argument("--strategy", default="structural")
    p.add_argument("--sources", nargs="*")
    p.add_argument("-k", type=int, default=5)
    a = p.parse_args()
    print(parse_refs(a.question))
    with connect() as conn:
        for r in search_refs(conn, a.question, a.strategy, a.sources, a.k):
            print(r.line())


if __name__ == "__main__":
    main()
