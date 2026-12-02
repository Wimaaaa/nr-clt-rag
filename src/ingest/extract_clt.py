"""Extract the CLT articles in force (Planalto compiled HTML) into data/interim/clt.jsonl.

Usage: python -m src.ingest.extract_clt

One line per article, with its hierarchy (título, capítulo, seção) and the list of
provisions: the caput and each parágrafo, each with its incisos and alíneas.

How the Planalto HTML is organized:
- No charset declared; the content is windows-1252.
- Repealed wordings stay in the text next to the one in force, struck through either with
  <strike> or with CSS line-through. Removing them is mandatory, or the RAG cites repealed law.
- Each provision is a <p>. Divisions come as "CAPÍTULO II" with the name in the next block,
  sometimes an <h5>.
- Annotations such as "(Redação dada pela Lei nº 13.467, de 2017)" and "(Vigência)" sit in
  the middle of the text; they go to the metadata.
- The CLT is preceded by the decree-law that approves it, with its own arts. 1º and 2º.
"""
import json
import re

from bs4 import BeautifulSoup

from src.config import DATA_INTERIM, DATA_RAW

# re.I: Planalto writes "TíTULO VI" (lower-case í) and leaves the upper case to CSS.
RE_DIVISION = re.compile(r"^(TÍTULO|CAPÍTULO|SEÇÃO)\s+([IVXLC]+(?:-[A-Z])?)\b\.?\s*(.*)$", re.I)
BLOCK_TAGS = ["p", "h1", "h2", "h3", "h4", "h5", "h6"]
# [\s.]*: the source has typos such as "Art. . 154" (arts. 154, 177, 180, 183, 188, 197, 402)
RE_ARTICLE = re.compile(r"^Art\.[\s.]*(\d+)(?:\s*[oº°](?=[\s.\-–]))?(-[A-Z])?\s*[.\-–]*\s*(.*)$", re.S)
RE_PARAGRAPH = re.compile(r"^§\s*(\d+)(?:\s*[oº°](?=[\s.\-–]))?\s*[.\-–]*\s*(.*)$", re.S)
RE_SOLE_PARAGRAPH = re.compile(r"^Parágrafo\s+único\s*[.\-–:]*\s*(.*)$", re.S | re.I)
RE_ANNOTATION = re.compile(
    r"\s*\((?:Redação dada|Incluíd[oa]|Acrescentad[oa]|Renumerad[oa]|Revogad[oa]|Vide|"
    r"Vigência|Produção de efeito|Regulamento|Expressão|Execução suspensa|Declarad)[^()]*"
    r"(?:\([^()]*\)[^()]*)*\)", re.I)


def _ordinal(n: str) -> str:
    """Legislative convention: ordinal up to 9 (art. 9º), cardinal from 10 (art. 10)."""
    return f"{n}º" if int(n) < 10 else n


def _clean(text: str) -> tuple[str, list[str]]:
    annotations = [a.strip(" ()") for a in RE_ANNOTATION.findall(text)]
    text = RE_ANNOTATION.sub("", text)
    return re.sub(r"\s+", " ", text).strip(), annotations


def _html_blocks() -> list[str]:
    html = (DATA_RAW / "clt.htm").read_bytes().decode("cp1252")
    soup = BeautifulSoup(html, "lxml")
    # Repealed text is struck through in two ways: <strike> tag or CSS line-through.
    for struck in soup.find_all(["strike", "s", "del"]):
        struck.decompose()
    for struck in soup.find_all(style=lambda s: s and "line-through" in s.replace(" ", "")):
        struck.decompose()
    for sup in soup.find_all("sup"):  # "§ 2<sup>o</sup>" -> "§ 2º"
        if sup.get_text().strip() in ("o", "º", "°"):
            sup.replace_with("º")
    texts = []
    for el in soup.find_all(BLOCK_TAGS):
        if el.find(BLOCK_TAGS):  # element with blocks inside: the text comes from the children
            continue
        text = re.sub(r"\s+", " ", el.get_text(" ")).strip()
        text = re.sub(r"(\d)\s+º", r"\1º", text)
        if text == "ANEXO":  # the annexed tables come after art. 922
            break
        if text:
            texts.append(text)
    return texts


def extract() -> list[dict]:
    blocks = _html_blocks()
    start = next(i for i, t in enumerate(blocks) if t.upper() == "TÍTULO I")  # skip the decree
    hierarchy = {"TÍTULO": "", "CAPÍTULO": "", "SEÇÃO": ""}
    articles: list[dict] = []
    pending_name = None  # division whose name comes in the next block
    last_key = (0, "")

    for raw in blocks[start:]:
        text, annotations = _clean(raw)
        if not text:
            continue  # only "(Revogado pela ...)" was left of a struck provision

        if pending_name:
            # the division name comes in the next block (sometimes lower case + CSS uppercase)
            if not (RE_ARTICLE.match(text) or RE_DIVISION.match(text)) and len(text) < 160:
                hierarchy[pending_name] += f" - {text.capitalize()}"
                pending_name = None
                continue
            pending_name = None

        m = RE_DIVISION.match(text)
        if m:
            level = m.group(1).upper()  # "TíTULO" -> "TÍTULO", "Seção" -> "SEÇÃO"
            hierarchy[level] = f"{level.capitalize()} {m.group(2)}"
            if m.group(3):
                hierarchy[level] += f" - {m.group(3).capitalize()}"
            else:
                pending_name = level
            # a new division resets the levels below it
            levels = list(hierarchy)
            for lower in levels[levels.index(level) + 1:]:
                hierarchy[lower] = ""
            continue

        m = RE_ARTICLE.match(text)
        if m:
            number, suffix, body = m.group(1), m.group(2) or "", m.group(3)
            key = (int(number), suffix)
            # a number that does not move forward is a citation in the text, not a new article
            if key > last_key:
                last_key = key
                ref = f"art. {_ordinal(number)}{suffix}"
                articles.append({
                    "standard": "CLT", "ref": ref, "number": f"{number}{suffix}",
                    "title": hierarchy["TÍTULO"], "chapter": hierarchy["CAPÍTULO"],
                    "section": hierarchy["SEÇÃO"],
                    "provisions": [{"ref": ref, "text": f"Art. {_ordinal(number)}{suffix}. {body}"}],
                    "annotations": annotations,
                })
                continue

        if not articles:
            continue
        article = articles[-1]
        article["annotations"] += annotations

        m = RE_PARAGRAPH.match(text)
        if m:
            ref = f"{article['ref']}, § {_ordinal(m.group(1))}"
            article["provisions"].append({"ref": ref, "text": f"§ {_ordinal(m.group(1))} {m.group(2)}"})
            continue
        m = RE_SOLE_PARAGRAPH.match(text)
        if m:
            ref = f"{article['ref']}, parágrafo único"
            article["provisions"].append({"ref": ref, "text": f"Parágrafo único. {m.group(1)}"})
            continue
        # inciso, alínea or continuation: belongs to the last provision
        article["provisions"][-1]["text"] += "\n" + text

    return [a for a in articles if not _repealed(a)]


def _repealed(article: dict) -> bool:
    """Article whose caput is empty once annotations are removed (e.g. 'Art. 56 - (Revogado)')."""
    caput = article["provisions"][0]["text"]
    return len(article["provisions"]) == 1 and re.fullmatch(r"Art\. [\dº\-A-Z]+\.\s*", caput) is not None


def main() -> None:
    articles = extract()
    DATA_INTERIM.mkdir(parents=True, exist_ok=True)
    target = DATA_INTERIM / "clt.jsonl"
    with target.open("w", encoding="utf-8") as f:
        for a in articles:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    titles: dict[str, int] = {}
    for a in articles:
        titles[a["title"]] = titles.get(a["title"], 0) + 1
    print(f"CLT: {len(articles)} articles -> {target.name}")
    for t, n in titles.items():
        print(f"  {n:>4}  {t}")


if __name__ == "__main__":
    main()
