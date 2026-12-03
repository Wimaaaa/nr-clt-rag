"""The agent's tools: search passages and fetch an item by reference.

The schemas (pydantic classes) are what the model sees: the class docstring is the tool's
description and decides when the model calls it. Execution is plain Python with the
database connection; each call returns the text for the model and the citation labels of
the chunks it showed, which are the only labels the answer may cite.
"""
from pydantic import BaseModel, Field

from src.agent.citations import label, to_ref
from src.index.embeddings import embed
from src.retrieval.hybrid_search import search
from src.retrieval.ref_lookup import RefQuery, citing, lookup, parse_refs
from src.retrieval.vector_search import Result

SEARCH_K = 5      # passages per search the model asks for
FIRST_K = 10      # passages of the first search, with the user's literal question: its
                  # recall@10 was measured (ADR 0009 table: answers at ranks 6 and 8)
ITEM_LIMIT = 8    # chunks per get_item: a long CLT article or a section's children
CITED_BY = 5      # "Citado por" labels per passage


class SearchPassages(BaseModel):
    """Search the indexed regulations (CLT and NRs) for passages relevant to a question.
    Returns the most relevant passages, each with the labels it may be cited by. Write the
    query as a question or with the regulation's own vocabulary; search again with other
    words if the passages do not answer."""
    query: str = Field(description="what to look for, in Portuguese")
    sources: list[str] | None = Field(
        default=None, description='restrict to these sources, e.g. ["CLT"] or ["NR-12"]')


class GetItem(BaseModel):
    """Fetch the full text of a provision by its reference: an article of the CLT
    ("art. 29", "art. 59, § 2º") or an item of an NR ("item 12.6", "Anexo VIII, item 2.7").
    Use it when a passage refers to another provision ("conforme o art. 29", "subitem
    12.5.1"), one listed under "Citado por" (provisions that cite a passage, e.g. the
    article that sets the fine for breaking it), or one the question names. A section
    number returns its items."""
    ref: str = Field(description='the reference, as cited: "art. 29", "item 12.6.1", ...')
    source: str | None = Field(default=None, description='"CLT" or "NR-12"; optional')


TOOLS = [SearchPassages, GetItem]


def _passage(r: Result, cited_by: list[tuple[str, str]] = ()) -> tuple[str, list[str]]:
    own = [label(r.source, ref) for ref in r.refs]
    main = label(r.source, r.ref) if r.ref else own[0]
    others = [x for x in own if x != main]
    head = main + (f" (também citável: {'; '.join(others)})" if others else "")
    block = f"--- {head}\nCaminho: {r.hierarchy}\n{r.content}"
    if cited_by:
        block += "\nCitado por: " + "; ".join(label(s, ref) for s, ref in cited_by)
    return block, own


def annex_general(conn, source: str, block: str) -> list[Result]:
    """The general provisions of an annex: its first section, when the annex has several.

    Anexo X opens with "Introdução" (1.3: machines without an emergency-stop requirement
    are exempt from it), Anexo VIII with "Prensas" (1.x). These apply to every item of the
    annex, but a search for one machine does not bring them. Single-section annexes have no
    separate general part; the Anexo XII definitions are excluded (about 2,000 tokens, and
    each definition is retrieved on its own).
    """
    rows = conn.execute(
        """with s as (select section_title, min(position) as first from chunks
                      where strategy = 'structural' and source = %s
                        and metadata->>'block' = %s group by section_title)
           select id, source, ref, metadata->'refs', hierarchy, content, 1.0 from chunks
           where strategy = 'structural' and source = %s and metadata->>'block' = %s
             and (select count(*) from s) > 1
             and section_title = (select section_title from s order by first limit 1)
             and section_title <> 'Definições'
           order by position""", [source, block, source, block]).fetchall()
    return [Result(*row) for row in rows]


def _format(conn, results: list[Result]) -> tuple[str, set[str]]:
    """Passages for the model, each with its citable labels and the provisions that cite it,
    followed by the general provisions of every annex the passages come from.

    "Citado por" lists labels only, not text: to cite one, the model must fetch it first.
    It is how the agent reaches a consequence stated elsewhere (art. 29 sets the duty,
    art. 29-A, which cites it, sets the fine). The annex's general provisions are added at
    answer time, not to each chunk's indexed text: there they would make the vectors of an
    annex's 30 machines alike.
    """
    shown = {(r.source, r.ref) for r in results}
    blocks, labels = [], set()
    for r in results:
        cited_by = [c for c in citing(conn, r.source, r.ref, limit=CITED_BY)
                    if c not in shown] if r.ref else []
        text, own = _passage(r, cited_by)
        blocks.append(text)
        labels.update(own)
    ids = {r.id for r in results}
    annexes = dict.fromkeys((r.source, r.ref.split(":")[0]) for r in results
                            if r.ref and r.ref.startswith("Anexo "))
    for source, block in annexes:
        general = [g for g in annex_general(conn, source, block) if g.id not in ids]
        if not general:
            continue
        blocks.append(f"=== Disposições gerais do {block} da {source} (valem para todos os "
                      f"itens do anexo):")
        for g in general:
            text, own = _passage(g)
            blocks.append(text)
            labels.update(own)
            ids.add(g.id)
    return "\n\n".join(blocks), labels


def search_passages(conn, args: SearchPassages, run_id: str,
                    k: int = SEARCH_K) -> tuple[str, set[str]]:
    vector = embed([args.query], "agent_search", run_id)[0]
    results = search(conn, args.query, sources=args.sources or None, k=k, vector=vector)
    if not results:
        return "Nenhuma passagem encontrada.", set()
    return _format(conn, results)


def get_item(conn, args: GetItem, run_id: str) -> tuple[str, set[str]]:
    sources = [args.source] if args.source else None
    ref = args.ref.strip().strip("[]")
    for prefix in ("CLT, ", "NR-10, ", "NR-11, ", "NR-12, "):  # a whole label was passed
        if ref.startswith(prefix):
            sources, ref = [prefix[:-2]], ref[len(prefix):]
    # First the exact index ref (labels round-trip), then the reference parser
    # ("§ 2º do art. 59", "item 2.7 do Anexo VIII").
    queries = [RefQuery((to_ref(ref),), None, True), *parse_refs(ref)]
    for rq in queries:
        results = lookup(conn, rq, sources=sources, limit=ITEM_LIMIT)
        if results:
            return _format(conn, results)
    return f"Referência não encontrada no índice: {args.ref}.", set()


def run(conn, name: str, args: dict, run_id: str, k: int = SEARCH_K) -> tuple[str, set[str]]:
    if name == "SearchPassages":
        return search_passages(conn, SearchPassages(**args), run_id, k)
    if name == "GetItem":
        return get_item(conn, GetItem(**args), run_id)
    return f"Ferramenta desconhecida: {name}.", set()

