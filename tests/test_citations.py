"""Citation label cases (no database). Run: python -m tests.test_citations"""
from src.agent.citations import check, display, find, label, to_ref

DISPLAY = {
    ("CLT", "art. 59, § 2º"): "art. 59, § 2º",
    ("NR-12", "12.6.1"): "item 12.6.1",
    ("NR-12", "Anexo VIII:2.7"): "Anexo VIII, item 2.7",
    ("NR-12", "Anexo IV:Ação positiva"): "Anexo IV, Ação positiva",
    ("NR-12", "Anexo XII:1:Eslinga, linga ou lingada"): "Anexo XII, item 1, Eslinga, linga ou lingada",
    ("NR-12", "Anexo XII:1:Plano de movimentação de carga (Plano de Rigging)"):
        "Anexo XII, item 1, Plano de movimentação de carga (Plano de Rigging)",
    ("NR-12", "Anexo XII:Cesto suspenso"): "Anexo XII, Cesto suspenso",
    ("NR-10", "Glossário:Extra-Baixa Tensão (EBT)"): "Glossário, Extra-Baixa Tensão (EBT)",
    ("NR-10", "Anexo II"): "Anexo II",                  # annex with no numbered items
    ("NR-10", "Anexo III:1"): "Anexo III, item 1",
    ("NR-11", "Anexo I:3.1.1.1.1.1"): "Anexo I, item 3.1.1.1.1.1",
    ("NR-12", "Anexo I:A.1.3"): "Anexo I, item A.1.3",   # lettered part of an annex
    ("NR-12", "Anexo I:B.2"): "Anexo I, item B.2",
    ("NR-12", "Anexo XII:Lista de verificação Nº 1"): "Anexo XII, Lista de verificação Nº 1",
    ("NR-12", "Anexo XI:Quadro I"): "Anexo XI, Quadro I",
}


def test_display_round_trip():
    for (source, ref), shown in DISPLAY.items():
        assert display(source, ref) == shown, (ref, display(source, ref))
        if source != "CLT":
            assert to_ref(shown) == ref, (shown, to_ref(shown))
    assert to_ref("art. 29") == "art. 29"


def test_check():
    retrieved = {label("CLT", "art. 59"), label("CLT", "art. 59, § 2º"),
                 label("NR-12", "Anexo XII:1:Berço")}
    answer = ("O limite é de 2 horas [CLT, art. 59]; a compensação está no [CLT, art. 59, § 2º] "
              "e o berço em [NR-12, Anexo XII, item 1, Berço]. Ver também [CLT, art. 61] "
              "e [CLT, art. 59] de novo.")
    assert find(answer)[0] == "[CLT, art. 59]" and len(find(answer)) == 4
    valid, invalid = check(answer, retrieved)
    assert valid == ["[CLT, art. 59]", "[CLT, art. 59, § 2º]", "[NR-12, Anexo XII, item 1, Berço]"]
    assert invalid == ["[CLT, art. 61]"]
    assert check("sem citações", retrieved) == ([], [])
    # Below the indexed level: valid through the parent, reported as the parent.
    retrieved |= {label("NR-12", "Anexo III:12"), label("CLT", "art. 482")}
    for below, parent in [("[NR-12, Anexo III, item 12, a)]", "[NR-12, Anexo III, item 12]"),
                          ("[NR-12, Anexo III, item 12, a]", "[NR-12, Anexo III, item 12]"),
                          ("[CLT, art. 482, alínea f]", "[CLT, art. 482]"),
                          ('[CLT, art. 482, alínea "f"]', "[CLT, art. 482]"),
                          ("[CLT, art. 59, § 2º, inciso II]", "[CLT, art. 59, § 2º]")]:
        assert check(f"texto {below}.", retrieved) == ([parent], []), below
    assert check("[NR-12, Anexo III, item 13, a)]", retrieved) == ([], ["[NR-12, Anexo III, item 13, a)]"])
    # A term is not mistaken for an alínea.
    assert check("[NR-12, Anexo XII, item 1, Berço]", retrieved)[0] == ["[NR-12, Anexo XII, item 1, Berço]"]


if __name__ == "__main__":
    test_display_round_trip()
    test_check()
    print("ok")
