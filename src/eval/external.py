"""External answer key (phase 9, part B): check the ChatGPT questions' quotes, then evaluate.

Usage:
  python -m src.eval.external check [--inputs eval/external/*.jsonl] [--prefix eval/external]
  python -m src.eval.external run   [--inputs ...] [--prefix ...] [--only ID ...] [--workers 4]

check (no model, no database): every evidence quote is looked up in the extracted items
(eval/external/PROMPT.md has the format). Classes:
- found: the quote is in the item its "location" names;
- found-elsewhere: the quote is in another item (our numbering or theirs is wrong);
- not-found, split by a search of the raw source: "extraction loss" (in the source text in
  force, in no item), "revoked" (only in revoked or struck text: a bad question), "invented"
  (nowhere: a bad question).
Matching ignores case, accents, quotes, dashes, line breaks, line-end hyphens, item numbers
and amendment notes; fuzzy matches report a score. A quote copied from a table in the PDF's
column layout is matched with its words in any order, since the extractor rewrites each row
as a sentence. Questions whose quotes are all found go to
<prefix>_questions.jsonl in the format of eval/questions.jsonl (expected refs: where the
quotes were found); out-of-scope ones to <prefix>_out_of_scope.jsonl. Report:
<prefix>_check.md.

run: check, then the agent on every passing question (and the out-of-scope ones), the
default search's rank, and an LLM judge (chat model, through the ledger) comparing the
agent's answer with the reference answer: correct, partial, wrong, refused. Every question
that is not correct gets a cause: retrieval (the agent never saw an expected provision) or
answer (it did); bad questions and extraction losses come from the check. Report:
<prefix>_results.md, broken down by source, block, kind and focus.

The external key is kept apart from eval/questions.jsonl so the curated figures stay
comparable (python -m src.eval.run --questions <prefix>_questions.jsonl for all
configurations).
"""
import argparse
import glob
import json
import re
import time
import uuid
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from decimal import Decimal
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from src import ledger
from src.config import DATA_INTERIM, env
from src.ingest.extract_clt import _clean
from src.ingest.extract_nr import RE_AMENDMENT
from src.ingest.source_text import Stream, clt_stream, normalize, nr_stream, words

SOURCES = ("NR-10", "NR-11", "NR-12", "CLT")
FOUND_MIN = 0.85     # share of the quote's words matched, in order, to count as found
CANDIDATES = 8       # items scored in full per quote (picked by shared word trigrams)
KINDS = ("paraphrase", "vocabulary", "reference")


# --- extracted units -----------------------------------------------------------------------

@dataclass
class Unit:
    source: str
    ref: str
    block: str           # NR: "body", "Anexo IV", "Glossário"; CLT: the título
    tokens: list[str]


@lru_cache(maxsize=None)
def units() -> dict[str, list[Unit]]:
    """Extracted items (NR) and provisions (CLT), in document order, from data/interim."""
    out = {}
    for s in SOURCES:
        path = DATA_INTERIM / f"{s.lower()}.jsonl"
        rows = [json.loads(l) for l in path.open(encoding="utf-8")]
        if s == "CLT":
            out[s] = [Unit(s, p["ref"], a["title"].split(" - ")[0], words(p["text"]))
                      for a in rows for p in a["provisions"]]
        else:
            out[s] = [Unit(s, r["ref"], r["block"], words(r["text"])) for r in rows]
    return out


def _trigrams(tokens):
    return {tuple(tokens[i:i + 3]) for i in range(len(tokens) - 2)}


@lru_cache(maxsize=None)
def _unit_index(source: str) -> dict[tuple, list[int]]:
    index = defaultdict(list)
    for k, u in enumerate(units()[source]):
        for g in _trigrams(u.tokens):
            index[g].append(k)
    return index


def score(quote: list[str], target: list[str]) -> float:
    """Share of the quote's words found in the target in the same order."""
    if not quote:
        return 0.0
    m = SequenceMatcher(None, quote, target, autojunk=False)
    return sum(b.size for b in m.get_matching_blocks()) / len(quote)


def bag_score(quote: list[str], target: list[str]) -> float:
    """Share of the quote's words found in the target in any order."""
    if not quote:
        return 0.0
    have = Counter(target)
    return sum(min(n, have[w]) for w, n in Counter(quote).items()) / len(quote)


# A quote copied from a table keeps the PDF's column layout (runs of spaces); the extractor
# rewrites each row as a sentence ("Faixa de tensão ≥480 e <700: ... Rr = 5,20 m"), so the
# words are there but not in order.
RE_TABLE_LAYOUT = re.compile(r"\S {3,}\S")


def quote_tokens(source: str, quote: str) -> list[str]:
    # amendment notes are not in the items: "(Redação dada pela Lei nº 13.467, de 2017)"
    text = _clean(quote)[0] if source == "CLT" else RE_AMENDMENT.sub(" ", quote)
    return words(text)


def match_units(source: str, quote: list[str],
                location: str | None = None) -> tuple[float, list[Unit]]:
    """Best match of the quote in one item, or in two consecutive items. The same sentence
    may be printed in two annexes (NR-12 Anexo VI 7.2.1.2 and Anexo VII 2.9): on a tie, the
    single item wins over a pair, then the item the location names."""
    us = units()[source]
    votes = Counter(k for g in _trigrams(quote) for k in _unit_index(source).get(g, ()))
    if not votes and len(quote) < 3:  # a very short quote: try every item
        votes = Counter(range(len(us)))
    scored = []
    for k, _ in votes.most_common(CANDIDATES):
        for group in ([us[k]], us[k:k + 2], us[max(0, k - 1):k + 1]):
            s = score(quote, [t for u in group for t in u.tokens])
            agrees = any(location_agrees(location, u.ref) for u in group)
            scored.append((round(s, 2), -len(group), agrees, s, group))
    if not scored:
        return 0.0, []
    *_, best, group = max(scored, key=lambda x: x[:3])
    return best, group


def match_table(source: str, quote: list[str],
                location: str | None = None) -> tuple[float, list[Unit]]:
    """Best single item for a quote copied from a table, its words in any order. Every item
    is scored: a table row quote is mostly numbers and shares no word trigram with the row
    the extractor wrote. On a tie, the item the location names, then the shortest."""
    best = max(units()[source], key=lambda u: (round(bag_score(quote, u.tokens), 2),
                                               location_agrees(location, u.ref),
                                               -len(u.tokens)))
    return bag_score(quote, best.tokens), [best]


@lru_cache(maxsize=None)
def _raw_index(source: str, keep_struck: bool) -> tuple[Stream, dict[tuple, list[int]]]:
    raw = clt_stream(keep_struck) if source == "CLT" else nr_stream(source).stream
    index = defaultdict(list)
    for i in range(len(raw.tokens) - 2):
        index[tuple(raw.tokens[i:i + 3])].append(i)
    return raw, index


def match_raw(source: str, quote: list[str], keep_struck: bool = False):
    """(score, repealed share) of the best window of the raw source text."""
    raw, index = _raw_index(source, keep_struck)
    offsets = Counter(p - i for i in range(len(quote) - 2)
                      for p in index.get(tuple(quote[i:i + 3]), ()))
    best, repealed = 0.0, 0.0
    for start, _ in offsets.most_common(3):
        lo, hi = max(0, start - 5), max(0, start) + len(quote) + 5
        s = score(quote, raw.tokens[lo:hi])
        if s > best:
            best = s
            span = range(max(0, start), min(len(raw.tokens), start + len(quote)))
            repealed = sum(k in raw.repealed for k in span) / max(1, len(span))
    return best, repealed


# --- locations -----------------------------------------------------------------------------

def _ordinal(n: str) -> str:
    return f"{n}º" if int(n) < 10 else n


def location_ref(source: str, location: str) -> str | None:
    """The ref a location names, at the level we index ("CLT, art. 482, alínea f" ->
    "art. 482"; "NR-12, Anexo I, seção B, item 2" -> "Anexo I:B.2"); None if unreadable."""
    loc = location.replace("“", "'").replace("”", "'").replace('"', "'")
    if source == "CLT":
        m = re.search(r"\bart(?:igo)?\.?\s*(\d+)\s*[º°o]?\s*(-\s*[A-Z])?\b", loc, re.I)
        if not m:
            return None
        ref = f"art. {_ordinal(m[1])}" + (f"-{m[2][-1].upper()}" if m[2] else "")
        p = re.search(r"§\s*(\d+)\s*[º°o]?\s*(-\s*[A-Z])?", loc)
        if p:
            ref += f", § {_ordinal(p[1])}" + (f"-{p[2][-1].upper()}" if p[2] else "")
        elif re.search(r"par[áa]grafo\s+[úu]nico", loc, re.I):
            ref += ", parágrafo único"
        return ref
    annex = re.search(r"\bAnexo\s+([IVXL]+)\b", loc, re.I)
    block = f"Anexo {annex[1].upper()}" if annex else None
    term = re.search(r"\btermo\s+'([^']+)'", loc, re.I)
    if term:
        return f"{block or 'Glossário'}:{term[1].strip()}"
    part = re.search(r"\b(?:se[çc][ãa]o|parte)\s+([A-Z])\b", loc)
    item = re.search(r"\b(?:sub)?ite(?:m|ns)\s+((?:[A-Z]\.)?\d+(?:\.\d+)*)", loc, re.I)
    quadro = re.search(r"\bquadro\s+([IVX]+)\b", loc, re.I)
    if item:
        number = item[1]
        if part and not re.match(r"[A-Z]\.", number):
            number = f"{part[1]}.{number}"
        return f"{block}:{number}" if block else number
    if quadro and block:
        return f"{block}:Quadro {quadro[1].upper()}"
    return block


def _key(ref: str) -> str:
    return re.sub(r"(\d)\s*[º°o]", r"\1", normalize(ref))


def location_agrees(location: str | None, ref: str) -> bool:
    """The matched ref is the location or lies under it (a term of the item, a parágrafo
    of the article, a subitem of a cited item)."""
    if not location:
        return False
    loc, r = _key(location), _key(ref)
    return r == loc or any(r.startswith(loc + sep) for sep in (":", ".", ","))


# --- check ---------------------------------------------------------------------------------

@dataclass
class Evidence:
    location: str
    quote: str
    cls: str = ""                 # found, found-elsewhere, not-found
    detail: str = ""              # not-found: extraction loss, revoked, invented
    score: float = 0.0
    refs: list[str] = field(default_factory=list)
    location_ref: str | None = None


@dataclass
class Checked:
    q: dict
    status: str                   # pass, bad, extraction, out-of-scope, note
    reason: str = ""
    evidence: list[Evidence] = field(default_factory=list)
    expected: list[str] = field(default_factory=list)
    block: str = ""


def check_evidence(source: str, ev: Evidence) -> Evidence:
    tokens = quote_tokens(source, ev.quote)
    ev.location_ref = location_ref(source, ev.location)
    best, matched = match_units(source, tokens, ev.location_ref)
    if best < FOUND_MIN:  # the location may name another source
        for other in SOURCES:
            if other != source:
                s, m = match_units(other, tokens)
                if s > best:
                    best, matched = s, m
    if best < FOUND_MIN and RE_TABLE_LAYOUT.search(ev.quote):
        s, m = match_table(source, tokens, ev.location_ref)
        if s >= FOUND_MIN:
            best, matched, ev.detail = s, m, "table, words in any order"
    ev.score = round(best, 3)
    if best >= FOUND_MIN:
        ev.refs = [u.ref for u in matched]
        ev.cls = ("found" if any(location_agrees(ev.location_ref, r) for r in ev.refs)
                  else "found-elsewhere")
        if matched[0].source != source:
            ev.cls, ev.detail = "found-elsewhere", f"in {matched[0].source}"
        return ev
    ev.cls = "not-found"
    in_force, repealed = match_raw(source, tokens)
    if in_force >= FOUND_MIN:
        ev.detail = "revoked" if repealed > 0.5 else "extraction loss"
        ev.score = round(in_force, 3)
    elif source == "CLT" and match_raw(source, tokens, keep_struck=True)[0] >= FOUND_MIN:
        ev.detail = "revoked"
    else:
        ev.detail = "invented"
    return ev


def check_question(q: dict) -> Checked:
    source = q.get("source")
    if source == "note":
        return Checked(q, "note")
    if source == "none" or q.get("kind") == "out-of-scope":
        return Checked(q, "out-of-scope")
    missing = [k for k in ("id", "question", "kind", "evidence", "answer") if not q.get(k)]
    if source not in SOURCES or missing:
        return Checked(q, "bad", f"malformed: source {source!r}, missing {missing}")
    evidence = [check_evidence(source, Evidence(e.get("location", ""), e.get("quote", "")))
                for e in q["evidence"]]
    c = Checked(q, "pass", evidence=evidence)
    details = {e.detail for e in evidence if e.cls == "not-found"}
    if details & {"invented", "revoked"}:
        c.status, c.reason = "bad", ", ".join(sorted(details & {"invented", "revoked"})) + " quote"
    elif "extraction loss" in details:
        c.status, c.reason = "extraction", "quote in the source, in no item"
    else:
        c.expected = list(dict.fromkeys(r for e in evidence for r in e.refs))
        by_ref = {u.ref: u for u in units()[source]}
        c.block = by_ref[c.expected[0]].block if c.expected[0] in by_ref else ""
    if not c.block and evidence and evidence[0].location_ref:
        lr = evidence[0].location_ref
        c.block = lr.split(":")[0] if ":" in lr else ("body" if source != "CLT" else "")
    return c


def load_inputs(patterns: list[str]) -> list[dict]:
    rows, seen = [], Counter()
    for path in sorted({p for pattern in patterns for p in glob.glob(pattern)}):
        for n, line in enumerate(Path(path).open(encoding="utf-8"), start=1):
            line = line.strip()
            if not line or line.startswith("```"):
                continue
            try:
                q = json.loads(line)
            except json.JSONDecodeError as e:
                q = {"id": f"{Path(path).name}:{n}", "source": "?", "error": str(e)}
            q["_file"] = Path(path).name
            seen[q.get("id")] += 1
            rows.append(q)
    for q in rows:
        if seen[q.get("id")] > 1:
            q["_duplicate"] = True
    return rows


def check_all(patterns: list[str]) -> list[Checked]:
    out = []
    for q in load_inputs(patterns):
        c = check_question(q)
        if q.get("_duplicate") and c.status == "pass":
            c.status, c.reason = "bad", "duplicated id"
        if "error" in q:
            c.status, c.reason = "bad", f"not JSON: {q['error']}"
        out.append(c)
    return out


def write_questions(checked: list[Checked], prefix: str) -> tuple[Path, Path]:
    qpath, opath = Path(f"{prefix}_questions.jsonl"), Path(f"{prefix}_out_of_scope.jsonl")
    with qpath.open("w", encoding="utf-8", newline="\n") as f:
        for c in checked:
            if c.status == "pass":
                q = c.q
                row = {"id": q["id"], "question": q["question"], "expected": c.expected,
                       "source": q["source"], "kind": q["kind"], "note": "external key",
                       "focus": q.get("focus", ""), "block": c.block, "answer": q["answer"],
                       "check": [e.cls for e in c.evidence]}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with opath.open("w", encoding="utf-8", newline="\n") as f:
        for c in checked:
            if c.status == "out-of-scope":
                q = c.q
                f.write(json.dumps({"id": q.get("id"), "question": q.get("question", ""),
                                    "answer": q.get("answer", "")}, ensure_ascii=False) + "\n")
    return qpath, opath


def check_report(checked: list[Checked]) -> list[str]:
    status = Counter(c.status for c in checked)
    classes = Counter(f"{e.cls}{' (' + e.detail + ')' if e.detail else ''}"
                      for c in checked for e in c.evidence)
    lines = ["## Quote check", "",
             f"{len(checked)} objects: " + ", ".join(f"{v} {k}" for k, v in status.most_common())
             + ". Evidence quotes: " + ", ".join(f"{v} {k}" for k, v in classes.most_common())
             + f". Found means at least {FOUND_MIN:.0%} of the quote's words in order.", ""]
    by = defaultdict(Counter)
    for c in checked:
        for e in c.evidence:
            by[c.q.get("source")][e.cls] += 1
    lines += ["| source | found | found-elsewhere | not-found |", "|---|---|---|---|"]
    lines += [f"| {s} | {n['found']} | {n['found-elsewhere']} | {n['not-found']} |"
              for s, n in sorted(by.items())]
    lines.append("")
    notes = [c.q for c in checked if c.status == "note"]
    if notes:
        lines += ["Notes from the question writer:", ""]
        lines += [f"- {json.dumps({k: v for k, v in q.items() if k != '_file'}, ensure_ascii=False)}"
                  for q in notes] + [""]
    elsewhere = [(c, e) for c in checked for e in c.evidence if e.cls == "found-elsewhere"]
    if elsewhere:
        lines += ["Found under another ref (check whose numbering is wrong):", "",
                  "| question | location | read as | found in | score |", "|---|---|---|---|---|"]
        lines += [f"| {c.q['id']} | {e.location} | {e.location_ref or '-'} | "
                  f"{', '.join(e.refs)}{' ' + e.detail if e.detail else ''} | {e.score:.2f} |"
                  for c, e in elsewhere]
        lines.append("")
    fuzzy = [(c, e) for c in checked for e in c.evidence if e.refs and e.score < 1]
    if fuzzy:
        lines += [f"Fuzzy matches (score below 1): {len(fuzzy)}; lowest: "
                  + ", ".join(f"{c.q['id']} {e.score:.2f}"
                              for c, e in sorted(fuzzy, key=lambda x: x[1].score)[:10]), ""]
    for status, title in (("extraction", "Extraction losses (quote in the source, in no item)"),
                          ("bad", "Bad questions (left out of the key)")):
        rows = [c for c in checked if c.status == status]
        lines += [f"{title}: {len(rows) or 'none'}", ""]
        for c in rows:
            ev = "; ".join(f"{e.location}: {e.cls} {e.detail} {e.score:.2f} "
                           f"\"{e.quote[:90]}\"" for e in c.evidence)
            lines.append(f"- {c.q.get('id')} ({c.q.get('_file')}): {c.reason}. {ev}")
        lines.append("")
    return lines


# --- run: agent, default search, judge -----------------------------------------------------

JUDGE = """Você avalia a resposta de um sistema a uma pergunta sobre normas trabalhistas,
comparando-a com a resposta de referência, que está correta.
Na primeira linha, uma palavra: correta, parcial, errada ou recusou. Na segunda, o motivo em
até 25 palavras.
- correta: diz o essencial da referência (valores, prazos, condições), com outras palavras
  ou com detalhes a mais que não a contradizem;
- parcial: acerta uma parte e omite ou erra outra parte essencial;
- errada: contradiz a referência ou responde outra coisa;
- recusou: diz que não encontrou base para responder.

Pergunta: {question}
Resposta de referência: {reference}
Resposta do sistema: {answer}"""
VERDICTS = {"correta": "correct", "parcial": "partial", "errada": "wrong", "recusou": "refused"}
JUDGE_OUTPUT_ESTIMATE = 1500  # output tokens assumed in the budget check (reasoning included)


def judge(question: str, reference: str, answer: str, run_id: str) -> tuple[str, str, Decimal]:
    """(verdict, reason, cost) from the chat model, recorded in the ledger."""
    from langchain_openai import ChatOpenAI

    from src.agent.graph import chat_model
    from src.index.embeddings import count_tokens

    name = chat_model()
    prompt = JUDGE.format(question=question, reference=reference, answer=answer)
    ledger.check_budget(ledger.cost(name, count_tokens(prompt), JUDGE_OUTPUT_ESTIMATE))
    llm = ChatOpenAI(model=name, api_key=env("OPENAI_API_KEY"), use_responses_api=True,
                     reasoning={"effort": "low"})
    reply = llm.invoke(prompt)
    usage = reply.usage_metadata or {}
    cost = ledger.record("external_judge", name, usage.get("input_tokens", 0),
                         usage.get("output_tokens", 0), run_id=run_id,
                         cached_input_tokens=(usage.get("input_token_details") or {})
                         .get("cache_read", 0))
    first, _, rest = reply.text.strip().partition("\n")
    word = re.sub(r"[^a-zà-ú]", "", first.strip().split(" ")[0].lower()) if first else ""
    return VERDICTS.get(word, "unparsed"), (rest.strip() or first)[:200], cost


@dataclass
class Outcome:
    c: Checked
    answer: object = None         # src.agent.graph.Answer
    rank: int | None = None       # default search, first expected ref
    retrieved: bool = False
    cited: bool = False
    verdict: str = ""
    reason: str = ""
    judge_cost: Decimal = Decimal(0)

    @property
    def cause(self) -> str:
        if self.verdict == "correct":
            return ""
        return "answer" if self.retrieved else "retrieval"


def run(checked: list[Checked], only: list[str] | None, workers: int) -> tuple[list, list]:
    from src.agent.citations import label
    from src.eval import agent_run
    from src.eval.run import evaluate
    from src.index.embeddings import embed
    from src.retrieval.vector_search import connect

    run_id = f"external-{uuid.uuid4().hex[:8]}"
    keep = lambda c: not only or c.q.get("id") in only
    in_scope = [Outcome(c) for c in checked if c.status == "pass" and keep(c)]
    out_scope = [Outcome(c) for c in checked if c.status == "out-of-scope" and keep(c)]
    if not in_scope and not out_scope:
        return [], []

    if in_scope:  # rank in the default search: structural, vector + reference shortcut
        with connect() as conn:
            vectors = embed([o.c.q["question"] for o in in_scope], "embedding_eval",
                            run_id=run_id)
            for o, v in zip(in_scope, vectors):
                q = {"question": o.c.q["question"], "expected": o.c.expected}
                o.rank = evaluate(conn, q, v, "structural", "vector", True, 0).rank

    everything = in_scope + out_scope
    with ThreadPoolExecutor(workers) as pool:
        answers = list(pool.map(agent_run._run, [{"question": o.c.q["question"]}
                                                 for o in everything]))
    for o, (_, a) in zip(everything, answers):
        o.answer = a
    for o in in_scope:
        a, source = o.answer, o.c.q["source"]
        expected = {label(source, r) for r in o.c.expected}
        o.retrieved, o.cited = bool(expected & a.retrieved), bool(expected & set(a.valid))
        if a.refused:
            o.verdict, o.reason = "refused", "fixed refusal"
        else:
            o.verdict, o.reason, o.judge_cost = judge(o.c.q["question"], o.c.q["answer"],
                                                      a.text, run_id)
    return in_scope, out_scope


def _breakdown(title: str, outcomes: list[Outcome], key) -> list[str]:
    groups = defaultdict(list)
    for o in outcomes:
        groups[key(o) or "-"].append(o)
    lines = [f"**By {title}**", "",
             f"| {title} | n | recall@5 | retrieved | cited | correct | partial | wrong | refused |",
             "|---|---|---|---|---|---|---|---|---|"]
    for g, os_ in sorted(groups.items(), key=lambda x: (-len(x[1]), x[0])):
        n = len(os_)
        v = Counter(o.verdict for o in os_)
        lines.append(f"| {g} | {n} | {sum(o.rank is not None and o.rank <= 5 for o in os_) / n:.2f}"
                     f" | {sum(o.retrieved for o in os_) / n:.2f} | {sum(o.cited for o in os_) / n:.2f}"
                     f" | {v['correct']} | {v['partial']} | {v['wrong']} | {v['refused']} |")
    return lines + [""]


def results_report(checked, in_scope, out_scope, inputs, seconds) -> str:
    from src.agent.graph import chat_model

    lines = ["# External answer key: results", "",
             f"Generated by `python -m src.eval.external run` from {', '.join(inputs)}. "
             f"Agent and judge: `{chat_model()}`. Default search: structural, vector + "
             "reference shortcut. A one-question difference between runs is noise.", ""]
    if in_scope:
        n = len(in_scope)
        v = Counter(o.verdict for o in in_scope)
        agent_cost = sum((o.answer.cost_usd for o in in_scope + out_scope), Decimal(0))
        judge_cost = sum((o.judge_cost for o in in_scope), Decimal(0))
        lines += ["## Summary", "",
                  f"- In scope ({n}): recall@5 "
                  f"{sum(o.rank is not None and o.rank <= 5 for o in in_scope) / n:.2f}, "
                  f"retrieved {sum(o.retrieved for o in in_scope) / n:.2f}, cited "
                  f"{sum(o.cited for o in in_scope) / n:.2f}, invalid citations "
                  f"{sum(len(o.answer.invalid) for o in in_scope)}; judge: "
                  + ", ".join(f"{v[k]} {k}" for k in ("correct", "partial", "wrong", "refused",
                                                      "unparsed") if v[k]) + ".",
                  f"- Out of scope ({len(out_scope)}): refused "
                  f"{sum(o.answer.refused for o in out_scope)}.",
                  f"- Causes of the in-scope questions not judged correct: "
                  + (", ".join(f"{k} {c}" for k, c in Counter(o.cause for o in in_scope
                                                               if o.cause).most_common())
                     or "none")
                  + f"; left out by the check: "
                  f"{sum(c.status == 'bad' for c in checked)} bad questions, "
                  f"{sum(c.status == 'extraction' for c in checked)} extraction losses.",
                  f"- Cost: agent USD {agent_cost:.4f}, judge USD {judge_cost:.4f}; "
                  f"{seconds:.0f} s.", ""]
        lines += _breakdown("source", in_scope, lambda o: o.c.q["source"])
        lines += _breakdown("block", in_scope, lambda o: f"{o.c.q['source']} {o.c.block}")
        lines += _breakdown("kind", in_scope, lambda o: o.c.q["kind"])
        lines += _breakdown("focus", in_scope, lambda o: o.c.q.get("focus"))
        failed = [o for o in in_scope if o.cause]
        lines += ["## Not judged correct", ""]
        if failed:
            lines += ["| question | cause | verdict | rank | expected | judge's reason |",
                      "|---|---|---|---|---|---|"]
            lines += [f"| {o.c.q['id']} | {o.cause} | {o.verdict} | {o.rank or '-'} | "
                      f"{', '.join(o.c.expected)} | {o.reason.replace('|', '/')} |"
                      for o in failed]
        else:
            lines.append("None.")
        lines.append("")
    if out_scope:
        lines += ["## Out of scope", "", "| question | refused | answer (start) |", "|---|---|---|"]
        lines += [f"| {o.c.q.get('id')} | {'yes' if o.answer.refused else '**no**'} | "
                  f"{o.answer.text[:90].replace(chr(10), ' ').replace('|', '/')} |"
                  for o in out_scope] + [""]
    return "\n".join(lines + check_report(checked))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=("check", "run"))
    p.add_argument("--inputs", nargs="*", default=["eval/external/*.jsonl"])
    p.add_argument("--prefix", default="eval/external",
                   help="output prefix: <prefix>_questions.jsonl, _out_of_scope.jsonl, "
                        "_check.md, _results.md")
    p.add_argument("--only", nargs="*", help="question ids to run (run only)")
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()

    checked = check_all(a.inputs)
    if not checked:
        raise SystemExit(f"no questions in {a.inputs}")
    qpath, opath = write_questions(checked, a.prefix)
    check_md = "\n".join(["# External answer key: quote check", "",
                          f"Generated by `python -m src.eval.external check` from "
                          f"{', '.join(a.inputs)}. Questions: `{qpath}`; out of scope: "
                          f"`{opath}`.", ""] + check_report(checked))
    Path(f"{a.prefix}_check.md").write_text(check_md + "\n", encoding="utf-8", newline="\n")
    print(check_md)
    if a.command == "run":
        start = time.perf_counter()
        in_scope, out_scope = run(checked, a.only, a.workers)
        text = results_report(checked, in_scope, out_scope, a.inputs,
                              time.perf_counter() - start)
        Path(f"{a.prefix}_results.md").write_text(text + "\n", encoding="utf-8", newline="\n")
        print(text.split("## Quote check")[0])


if __name__ == "__main__":
    main()
