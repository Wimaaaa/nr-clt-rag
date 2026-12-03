"""Extraction regression tests (no database, no model). Run: python -m tests.test_extraction_nr

Re-extracts NR-10, NR-11, NR-12 and the CLT from data/raw/ (the files are not in git; get
them with `python -m src.ingest.download`) and checks:
- the raw files still have the hash recorded in data/sources.json (a raw file rewritten by an
  editor, as clt.htm once was, extracts into garbage without an error);
- a snapshot per source in tests/snapshots/ (ref, text hash, section hash), reported as a
  diff by ref: gone, new, changed;
- fixed cases for bugs found so far (phase 6, phase 9 audit).

After a deliberate extractor change, read the diff, then rewrite the snapshots with
`python -m tests.test_extraction_nr --update`.
"""
import hashlib
import sys
from pathlib import Path

from src.config import DATA_RAW
from src.ingest import extract_clt, extract_nr
from src.ingest.download import content_hash, load_manifest

SNAPSHOTS = Path(__file__).parent / "snapshots"
NRS = ("NR-10", "NR-11", "NR-12")


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def extract_all() -> dict[str, dict[str, dict]]:
    """{source: {ref: {"text", "section"}}}, extracted now from data/raw."""
    out = {}
    for nr in NRS:
        items = extract_nr.extract(nr, DATA_RAW / f"{nr.lower()}.pdf")
        out[nr] = {i.ref: {"text": "\n".join(i.lines), "section": i.section_title} for i in items}
    out["CLT"] = {p["ref"]: {"text": p["text"], "section": " > ".join(
                      filter(None, (a["title"], a["chapter"], a["section"], a["heading"])))}
                  for a in extract_clt.extract() for p in a["provisions"]}
    return out


def snapshot_lines(rows: dict[str, dict]) -> list[str]:
    return [f"{ref}\t{_hash(r['text'])}\t{_hash(r['section'])}" for ref, r in rows.items()]


def diff_snapshot(source: str, rows: dict[str, dict]) -> list[str]:
    path = SNAPSHOTS / f"{source.lower()}.tsv"
    old = dict(l.split("\t", 1) for l in path.read_text(encoding="utf-8").splitlines())
    new = dict(l.split("\t", 1) for l in snapshot_lines(rows))
    problems = [f"{source}: gone {r}" for r in old if r not in new]
    problems += [f"{source}: new {r}" for r in new if r not in old]
    for r in old.keys() & new.keys():
        if old[r] != new[r]:
            (t0, s0), (t1, s1) = old[r].split("\t"), new[r].split("\t")
            what = [k for k, a, b in (("text", t0, t1), ("section", s0, s1)) if a != b]
            problems.append(f"{source}: changed {r} ({', '.join(what)})")
    return problems


def test_raw_files():
    for s in load_manifest():
        data = (DATA_RAW / s["file"]).read_bytes()
        assert content_hash(data, s["file"]) == s["sha256"], \
            f"{s['file']} differs from data/sources.json: download it again"


def test_fixed_cases(x: dict[str, dict[str, dict]]):
    nr10, nr11, nr12, clt = x["NR-10"], x["NR-11"], x["NR-12"], x["CLT"]

    # Phase 6. Revoked items with their text still printed are dropped (ADR 0004).
    for ref in ("10.13.1", "10.14.1", "10.14.5"):
        assert ref not in nr10, ref
    assert "11.2.6" not in nr11
    # Anexo XII definitions before item 1, once silently dropped.
    for term in ("Cesta aérea", "Cesto acoplado", "Cesto suspenso"):
        assert f"Anexo XII:{term}" in nr12, term
        assert nr12[f"Anexo XII:{term}"]["text"].startswith(term)
    # Annex general provisions: machines without an emergency-stop requirement are exempt.
    assert "dispensadas" in nr12["Anexo X:1.3"]["text"]
    # NR-10 table of radii rebuilt as self-describing rows, header on its own line.
    radii = nr10["Anexo II"]["text"].split("\n")
    assert ("Faixa de tensão ≥10 e <15 kV: raio da zona de risco Rr = 0,38 m; "
            "raio da zona controlada Rc = 1,38 m") in radii
    assert ("Faixa de tensão ≥480 e <700 kV: raio da zona de risco Rr = 5,20 m; "
            "raio da zona controlada Rc = 7,20 m") in radii
    assert any(l.startswith("Faixa de tensão nominal da instalação elétrica (kV);") for l in radii)
    assert sum(l.startswith("Faixa de tensão ") and " kV: " in l for l in radii) == 19
    # NR-10 glossary as its own block.
    assert "Glossário:Alta Tensão (AT)" in nr10

    # Phase 9 audit. NR-12 Anexo I has lettered parts that restart the numbering.
    for ref in ("A.1", "A.1.1", "A.1.2", "A.1.3", "A.1.4", "B.1", "B.1.1", "B.2", "B.2.1",
                "B.2.2"):
        assert f"Anexo I:{ref}" in nr12, ref
    assert "Anexo I:1.4" not in nr12 and "Anexo I:2" not in nr12
    assert "dobradeiras hidráulicas podem possuir" in nr12["Anexo I:B.1"]["text"]
    assert "Cálculo das distâncias" not in nr12["Anexo I:1"]["text"]
    assert nr12["Anexo I:B.2"]["section"].endswith("AOPD multizona em dobradeiras hidráulicas")
    # Quadros rebuilt from the PDF's table cells, one self-describing line per row.
    quadro = nr12["Anexo I:A.1.3"]["text"].split("\n")
    assert ("QUADRO I - Distância adicional C: Capacidade de Detecção mm: > 20 ≤ 30; "
            "Distância Adicional C mm: 130") in quadro
    assert sum(l.startswith("QUADRO I - Distância adicional C:") for l in quadro) == 5
    # A quadro no item refers to just before it is an item of its own.
    xi = nr12["Anexo XI:Quadro I"]["text"].split("\n")
    assert ("Quadro I - Máquinas excluídas: Tipo de máquina: Pulverizadores autopropelidos; "
            "marcado com X em: Item 9 Estrutura de proteção na capotagem EPC") in xi
    # a row cut by the page break ("Adubadoras" / "autopropelidas e tracionadas")
    assert any(l.startswith("Quadro I - Máquinas excluídas: Tipo de máquina: Adubadoras "
                            "autopropelidas e tracionadas;") for l in xi)
    assert sum(l.startswith("Quadro II - Exclusões") and "Descrição da Exclusão" in l
               for l in nr12["Anexo XI:Quadro II"]["text"].split("\n")) == 11
    assert "Quadro" not in nr12["Anexo XI:17"]["text"]
    # The form at the end of Anexo XII is one item; its field numbers are not items.
    assert "Anexo XII:Lista de verificação Nº 1" in nr12
    for n in ("9", "13", "14", "16"):
        assert f"Anexo XII:{n}" not in nr12, n
    assert "Lista de verificação" not in nr12["Anexo XII:8"]["text"]
    # Short subtitles ending with a period are headings, and their scope ends at a sibling.
    assert "Anexo IX:1.2.8" not in nr12
    assert nr12["Anexo IX:1.2.8.1"]["section"] == "Máquinas carrossel"
    assert nr12["Anexo IX:1.2.6.1"]["section"].startswith("Requisitos adicionais de segurança")
    # A sentence cut by a page that starts with the number it cites is rejoined.
    assert "referida no subitem 2.6.1 pode também" in nr12["Anexo VIII:2.6.4"]["text"]

    # Phase 9 audit, CLT. "§ 2º Revogado." with no parentheses is not indexed.
    assert "art. 432, § 2º" not in clt and "art. 433, parágrafo único" not in clt
    assert clt["art. 525"]["text"].endswith("nos seus serviços.")
    assert "art. 59, § 2º" in clt


def main() -> None:
    update = "--update" in sys.argv
    test_raw_files()
    x = extract_all()
    if update:
        SNAPSHOTS.mkdir(exist_ok=True)
        for source, rows in x.items():
            (SNAPSHOTS / f"{source.lower()}.tsv").write_text(
                "\n".join(snapshot_lines(rows)) + "\n", encoding="utf-8", newline="\n")
        print("snapshots written:", ", ".join(f"{s} {len(r)}" for s, r in x.items()))
    test_fixed_cases(x)
    problems = [p for source, rows in x.items() for p in diff_snapshot(source, rows)]
    if problems:
        print("\n".join(problems[:200]))
        raise SystemExit(f"{len(problems)} differences from tests/snapshots/; read them, then "
                         "rerun with --update if they are intended")
    print("ok")


if __name__ == "__main__":
    main()
