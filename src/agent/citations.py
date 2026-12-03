"""Citation labels shown to the model and checked in its answer (no database, no API).

A label is how a ref is cited in the answer: "[CLT, art. 59, § 2º]", "[NR-12, item 12.6.1]",
"[NR-12, Anexo VIII, item 2.7]", "[NR-12, Anexo IV, Ação positiva]" (glossary term),
"[NR-12, Anexo XII, item 1, Berço]" (definition inside a numbered item).

The check is deterministic: a citation is valid only if its label belongs to a chunk the
agent actually retrieved in this conversation. A citation below the indexed level
("[CLT, art. 482, alínea f]", "[NR-12, Anexo III, item 12, a)]") is valid when its parent
was retrieved: chunks stop at item/parágrafo, so the parent is what was verified.
"""
import re

RE_CITATION = re.compile(r"\[((?:CLT|NR-\d{2})),\s*([^\[\]]+?)\]")
# "A.1.3": item of a lettered part of an annex (NR-12 Anexo I, parts A and B)
RE_NUMBER = re.compile(r"^(?:[A-Z]\.)?\d+(?:\.\d+)*$")
# ", a)", ", alínea f", ', alínea "f"', ", inciso IV", ", IV" at the end of a citation
RE_BELOW = re.compile(r",\s*(?:al[íi]nea\s*[\"“]?[a-z][\"”]?|[a-z]\)?|(?:inciso\s*)?[IVXL]+)\]$")


def display(source: str, ref: str) -> str:
    """Index ref -> citable text ("Anexo VIII:2.7" -> "Anexo VIII, item 2.7")."""
    if source == "CLT":
        return ref
    if ":" not in ref:
        return f"item {ref}" if RE_NUMBER.match(ref) else ref
    block, rest = ref.split(":", 1)
    number, _, term = rest.partition(":")
    if not RE_NUMBER.match(number):  # glossary: "Anexo IV:Ação positiva"
        return f"{block}, {rest}"
    return f"{block}, item {number}" + (f", {term}" if term else "")


def to_ref(text: str) -> str:
    """Inverse of display, for get_item: "Anexo XII, item 1, Berço" -> "Anexo XII:1:Berço".

    Text that is not in display format comes back unchanged.
    """
    m = re.match(r"^(Anexo [IVXL]+), item ((?:[A-Z]\.)?\d+(?:\.\d+)*)(?:, (.+))?$", text)
    if m:
        return f"{m[1]}:{m[2]}" + (f":{m[3]}" if m[3] else "")
    m = re.match(r"^(Anexo [IVXL]+|Glossário), (.+)$", text)  # glossary term (NR-10 body)
    if m:
        return f"{m[1]}:{m[2]}"
    m = re.match(r"^item (\d+(?:\.\d+)*)$", text)
    return m[1] if m else text


def label(source: str, ref: str) -> str:
    return f"[{source}, {display(source, ref)}]"


def find(answer: str) -> list[str]:
    """Citation labels in the answer, in order, without repeats."""
    labels = (f"[{m[1]}, {m[2].strip()}]" for m in RE_CITATION.finditer(answer))
    return list(dict.fromkeys(labels))


def verified(citation: str, retrieved: set[str]) -> str | None:
    """The retrieved label backing the citation (itself or its parent), or None."""
    if citation in retrieved:
        return citation
    parent = RE_BELOW.sub("]", citation)
    return parent if parent != citation and parent in retrieved else None


def check(answer: str, retrieved: set[str]) -> tuple[list[str], list[str]]:
    """(valid, invalid) citations of the answer. Valid ones are given as the retrieved
    label that backs them (an alínea comes back as its item)."""
    valid, invalid = [], []
    for c in find(answer):
        v = verified(c, retrieved)
        if v is None:
            invalid.append(c)
        elif v not in valid:
            valid.append(v)
    return valid, invalid
