"""Build chunks from the extracted items, in two comparable strategies (ADR 0003).

Usage: python -m src.ingest.chunk NR-12 [...]
Output: data/interim/chunks-<source>-<strategy>.jsonl

- structural: one chunk per regulation item. Short items (< MIN_TOKENS) merge into their
  parent item, or into the previous chunk of the same section; long items (> MAX_TOKENS)
  split by alínea/definition, repeating the caput in every part. The embedded text carries
  the hierarchical path (standard > annex > section), which tells the vector what the item
  is about.
- fixed (baseline): windows of SIZE characters with OVERLAP, over the same clean text, with
  no added context. Each chunk lists in `refs` the items it touches, so the evaluation uses
  the same answer key for both strategies.
"""
import json
import re
import sys
from dataclasses import asdict, dataclass, field

import numpy as np

from src.config import DATA_INTERIM
from src.index.embeddings import count_tokens
from src.ingest.download import get_source

MIN_TOKENS = 30
MAX_TOKENS = 400
PART_TARGET = 300
SIZE, OVERLAP = 1000, 120
BODY = "body"


@dataclass
class Chunk:
    strategy: str
    source: str
    ref: str | None
    position: int
    hierarchy: str
    section_title: str | None
    content: str
    indexed_text: str
    metadata: dict = field(default_factory=dict)


def _items(source: str) -> list[dict]:
    path = DATA_INTERIM / f"{source.lower()}.jsonl"
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def _content(item: dict) -> str:
    """Citable text of the item, with its number in front (glossary text starts with the term)."""
    if item["text"].startswith(item["number"]):
        return item["text"]
    return f"{item['number']} {item['text']}"


def _context(item: dict, source: dict) -> list[str]:
    path = [source["title"]]
    if item["block"] != BODY:
        path.append(f"{item['block']} - {item['block_title'].capitalize()}")
        if item["section_title"] and item["section_title"].lower() != item["block_title"].lower():
            path.append(item["section_title"])
    elif item["section_title"]:
        path.append(item["section_title"])
    return path


def _parent(item: dict) -> str | None:
    if "." not in item["number"]:
        return None
    parent_number = item["number"].rsplit(".", 1)[0]
    return parent_number if item["block"] == BODY else f"{item['block']}:{parent_number}"


def _split(content: str) -> list[str]:
    """Split a long item into parts of up to ~PART_TARGET tokens, repeating the caput."""
    lines = content.split("\n")
    caput, rest = lines[0], lines[1:]
    if not rest:  # a single paragraph: split by sentence
        rest = re.split(r"(?<=[.;])\s+", caput)
        caput = ""
    parts, current, size = [], [], 0
    for line in rest:
        t = count_tokens(line)
        if current and size + t > PART_TARGET:
            parts.append(current)
            current, size = [], 0
        current.append(line)
        size += t
    if current:
        parts.append(current)
    return ["\n".join(([caput] if caput else []) + p) for p in parts]


def structural(source_id: str) -> list[Chunk]:
    source = get_source(source_id)
    chunks: list[Chunk] = []
    chunk_of_ref: dict[str, int] = {}

    def new(item: dict, content: str, **extra) -> int:
        path = _context(item, source)
        chunks.append(Chunk(
            strategy="structural", source=source_id, ref=item["ref"], position=len(chunks),
            hierarchy=" > ".join([*path, item["number"]]),
            section_title=item["section_title"], content=content,
            indexed_text=" > ".join(path) + "\n" + content,
            metadata={"refs": [item["ref"]], "block": item["block"], "page": item["page"],
                      "amendments": item["amendments"], "version": source["version"],
                      "valid_until": source["valid_until"], "source_url": source["url"],
                      **extra}))
        return len(chunks) - 1

    for item in _items(source_id):
        content = _content(item)
        tokens = count_tokens(content)

        if tokens < MIN_TOKENS:
            target = chunk_of_ref.get(_parent(item) or "")
            previous = chunks[-1] if chunks else None
            if target is None and previous and previous.metadata["block"] == item["block"] \
                    and previous.section_title == item["section_title"]:
                target = len(chunks) - 1
            if target is not None and count_tokens(chunks[target].content) + tokens <= MAX_TOKENS:
                c = chunks[target]
                c.content += "\n" + content
                c.indexed_text += "\n" + content
                c.metadata["refs"].append(item["ref"])
                c.metadata["amendments"] += item["amendments"]
                chunk_of_ref[item["ref"]] = target
                continue

        if tokens > MAX_TOKENS:
            parts = _split(content)
            first = None
            for i, part in enumerate(parts, start=1):
                idx = new(item, part, part=f"{i}/{len(parts)}")
                first = idx if first is None else first
            chunk_of_ref[item["ref"]] = first
        else:
            chunk_of_ref[item["ref"]] = new(item, content)
    return chunks


def fixed(source_id: str) -> list[Chunk]:
    """Baseline: character windows over the clean text, in document order."""
    source = get_source(source_id)
    pieces, spans, pos = [], [], 0
    block = section = None
    for item in _items(source_id):
        headers = []
        if item["block"] != block and item["block"] != BODY:
            headers.append(f"{item['block'].upper()} - {item['block_title']}")
        if item["section_title"] != section and item["section_title"]:
            headers.append(item["section_title"])
        block, section = item["block"], item["section_title"]
        for line in headers:
            pieces.append(line)
            pos += len(line) + 2
        content = _content(item)
        spans.append((pos, pos + len(content), item["ref"]))
        pieces.append(content)
        pos += len(content) + 2
    text = "\n\n".join(pieces)

    chunks, start = [], 0
    while start < len(text):
        end = min(start + SIZE, len(text))
        if end < len(text):  # back off to the last space so no word is cut
            space = text.rfind(" ", start + SIZE - 100, end)
            end = space if space > start else end
        window = text[start:end].strip()
        refs = [ref for a, b, ref in spans if a < end and b > start]
        chunks.append(Chunk(
            strategy="fixed", source=source_id, ref=None, position=len(chunks),
            hierarchy=source["title"], section_title=None, content=window,
            indexed_text=window,
            metadata={"refs": refs, "start": start, "end": end, "version": source["version"],
                      "valid_until": source["valid_until"], "source_url": source["url"]}))
        if end >= len(text):
            break
        nxt = end - OVERLAP
        space = text.find(" ", nxt, end)
        start = space + 1 if space != -1 else nxt
    return chunks


def save(chunks: list[Chunk], source_id: str, strategy: str) -> None:
    target = DATA_INTERIM / f"chunks-{source_id.lower()}-{strategy}.jsonl"
    with target.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    tokens = np.array([count_tokens(c.indexed_text) for c in chunks])
    p = np.percentile(tokens, [10, 50, 90, 99]).astype(int).tolist()
    print(f"{source_id} {strategy:10} {len(chunks):>5} chunks | tokens p10/p50/p90/p99={p} "
          f"max={tokens.max()} total={tokens.sum():,}")


def main(sources: list[str]) -> None:
    for source_id in sources:
        save(structural(source_id), source_id, "structural")
        save(fixed(source_id), source_id, "fixed")


if __name__ == "__main__":
    main(sys.argv[1:] or ["NR-12"])
