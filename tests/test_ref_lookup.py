"""Reference parsing cases (no database). Run: python -m tests.test_ref_lookup"""
from src.retrieval.ref_lookup import parse_refs

CASES = {
    "o que diz o art. 482?": [("art. 482",)],
    "art. 59-A": [("art. 59-A",)],
    "art. 58-a": [("art. 58-A",)],
    # A letter is a suffix only with the hyphen attached.
    "art. 59 - A empresa pode compensar?": [("art. 59",)],
    "artigo 59, § 2º": [("art. 59, § 2º", "art. 59")],
    "§ 2º do art. 59": [("art. 59, § 2º", "art. 59")],
    "art 1o da CLT": [("art. 1º",)],
    "art. 2º, § 2º": [("art. 2º, § 2º", "art. 2º")],
    "art. 59-B, parágrafo único": [("art. 59-B, parágrafo único", "art. 59-B")],
    "art. 11-A, § 1º": [("art. 11-A, § 1º", "art. 11-A")],
    "art. 59 e art. 61": [("art. 59",), ("art. 61",)],
    "item 12.38 da NR-12": [("12.38",)],
    "o que diz o item 12.6": [("12.6",)],
    "Anexo VIII, item 2.7": [("Anexo VIII:2.7",)],
    "item 2.7 do Anexo VIII da NR-12": [("Anexo VIII:2.7",)],
    "o Anexo IV": [("Anexo IV",)],
    "R$ 1.500,00 de multa": [],
    "férias vencidas": [],
}


def test_parse_refs():
    for question, expected in CASES.items():
        got = [rq.refs for rq in parse_refs(question)]
        assert got == expected, f"{question!r}: {got} != {expected}"


def test_sources():
    assert parse_refs("art. 59")[0].sources == ("CLT",)
    assert parse_refs("item 12.6.1")[0].sources == ("NR-12",)
    assert parse_refs("item 2.7 do Anexo VIII da NR-12")[0].sources == ("NR-12",)
    assert parse_refs("Anexo VIII, item 2.7")[0].sources is None


if __name__ == "__main__":
    test_parse_refs()
    test_sources()
    print("ok")
