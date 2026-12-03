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
import unicodedata

from bs4 import BeautifulSoup

from src.config import DATA_INTERIM, DATA_RAW

# re.I: Planalto writes "TíTULO VI" (lower-case í) and leaves the upper case to CSS. Accents
# may be missing ("CAPITULO VII") and the old spelling "SECÇÃO" still shows up.
RE_DIVISION = re.compile(
    r"^(T[ÍI]TULO|CAP[ÍI]TULO|SE[CÇ]?[ÇC][ÃA]O)\s+([IVXLC]+(?:-[A-Z])?)\b\.?\s*(.*)$", re.I)
DIVISION_LEVEL = {"TITULO": "TÍTULO", "CAPITULO": "CAPÍTULO", "SECAO": "SEÇÃO", "SECCAO": "SEÇÃO"}


def unidecode_upper(text: str) -> str:
    """Upper case without accents: "Secção" -> "SECCAO"."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.upper())
                   if not unicodedata.combining(c))
BLOCK_TAGS = ["p", "h1", "h2", "h3", "h4", "h5", "h6"]
# [\s.]*: the source has typos such as "Art. . 154" (arts. 154, 177, 180, 183, 188, 197, 402)
# and "Art 571." without the dot. The letter suffix may come without the hyphen ("Art. 401A.").
RE_ARTICLE = re.compile(
    r"^Art\.?[\s.]*(\d+)(?:\s*[oº°](?=[\s.\-–A-Z]))?(?:-?([A-Z])(?=[\s.\-–]))?\s*[.\-–]*\s*(.*)$", re.S)
# The suffix of "§ 1º-A" is decided in _paragraph_suffix: "§ 1º A penalidade" has none.
RE_PARAGRAPH = re.compile(r"^§\s*(\d+)(?:\s*[oº°](?=[\s.\-–A-Z]))?(.*)$", re.S)
RE_SOLE_PARAGRAPH = re.compile(r"^Parágrafo\s+único\s*[.\-–:]*\s*(.*)$", re.S | re.I)
# The closing ")" may be missing in the source ("(Redação dada pelo Decreto-lei nº 1.535, de
# 13.4.1977" dozens of times); an annotation is always the tail of its block, so "$" closes it.
RE_ANNOTATION = re.compile(
    r"\s*\(\s*(?:Redação dada|Incluíd[oa]|Acrescentad[oa]|Renumerad[oa]|Revogad[oa]|Vide|"
    r"Vigência|Produção de efeito|Regulamento|Expressão|Execução suspensa|Declarad|Suprimid[oa]|"
    r"Fica sem efeito|VETAD[OA])[^()]*(?:\([^()]*\)[^()]*)*(?:\)|$)", re.I)
# Annotations without the opening "(": "Redação restabelecida" never has one, and
# "(Redação dada ..., com vigência suspensa pelo ...)" loses it when only its first link is struck.
RE_LOOSE_ANNOTATION = re.compile(
    r"[\s,]*\(?((?:com vigência suspensa|Redação restabelecida)\b[^()]*)\)?", re.I)
RE_BARE_REPEAL = re.compile(r"[\s.\-–]*(?:Revogad[oa]|Vetad[oa]|VETAD[OA])[\s.]*", re.I)
# Inciso ("IV -") or alínea ("b)") opening a block.
RE_ITEM = re.compile(r"^(?:[IVXLC]+\s*[-–]|[a-z]\))")
# Block markers inserted in the tree; text between an end and the next start is orphan text.
START, END = "\x1e", "\x1f"
# Stands for a "Vigência encerrada" stamp: a lapsed provisional measure was here.
LAPSED = "\x02"


def _ordinal(n: str) -> str:
    """Legislative convention: ordinal up to 9 (art. 9º), cardinal from 10 (art. 10)."""
    return f"{n}º" if int(n) < 10 else n


def _clean(text: str) -> tuple[str, list[str]]:
    annotations = [a.strip(" ()") for a in RE_ANNOTATION.findall(text)]
    text = RE_ANNOTATION.sub("", text)
    annotations += [a.strip(" ,.()") for a in RE_LOOSE_ANNOTATION.findall(text)]
    text = RE_LOOSE_ANNOTATION.sub("", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    # a comma left after the annotation it followed: "... serviços. (Redação dada ...) ,"
    return re.sub(r"(?<=[.;:])\s+,$", "", text), annotations


def _paragraph_suffix(rest: str, base_seen: bool) -> tuple[str, str]:
    """Split "-A. O limite..." into ("-A", "O limite..."); "A penalidade..." has no suffix.

    The letter is a suffix when attached by a hyphen ("§ 1º-A"), followed by a dot
    ("§ 1º A. O limite"), or when the paragraph without the letter already exists in the
    article ("§ 3º B Caso haja", after § 3º). Otherwise "A" is the article of the sentence.
    """
    m = (re.match(r"^-([A-Z])(?=[\s.\-–:])\s*[.\-–:]*\s*(.*)$", rest, re.S)
         or re.match(r"^\s*[-–]?\s*([A-Z])\.\s*(.*)$", rest, re.S))
    if not m and base_seen:
        m = re.match(r"^\s*[-–]?\s*([A-Z])\s+(?=[A-ZÀ-Ú])(.*)$", rest, re.S)
    if m:
        return f"-{m.group(1)}", m.group(2)
    return "", re.sub(r"^[\s.\-–]*", "", rest)


def _is_heading(text: str, next_text: str) -> bool:
    """Unnumbered heading ("Trabalho aos domingos") right before an article."""
    return ((RE_ARTICLE.match(next_text) is not None or next_text == LAPSED)
            and len(text) < 120 and text[0].isupper()
            and not _ends_sentence(text) and not RE_ITEM.match(text)
            and not (RE_ARTICLE.match(text) or RE_PARAGRAPH.match(text)
                     or RE_SOLE_PARAGRAPH.match(text) or RE_DIVISION.match(text)))


def _ends_sentence(text: str) -> bool:
    return re.search(r"[.;:]$", RE_ANNOTATION.sub("", text).strip()) is not None


def _html_blocks(keep_struck: bool = False) -> list[str]:
    """Text blocks of the HTML, up to the annexed tables. keep_struck=True keeps the repealed
    wording (used only to tell a repealed quote from an invented one, src/eval/external.py)."""
    html = (DATA_RAW / "clt.htm").read_bytes().decode("cp1252")
    soup = BeautifulSoup(html, "lxml")
    # Repealed text is struck through in two ways: <strike> tag or CSS line-through.
    for struck in soup.find_all(["strike", "s", "del"]) if not keep_struck else []:
        struck.decompose()
    for struck in (soup.find_all(style=lambda s: s and "line-through" in s.replace(" ", ""))
                   if not keep_struck else []):
        struck.decompose()
    # Red stamps outside the strike. "Vigência encerrada" marks a lapsed provisional measure
    # whose wording is already struck: it becomes a marker, so that an unstruck heading of a
    # lapsed article is not attached to the next article. The others annotate the text in force.
    for a in soup.find_all("a"):
        label = re.sub(r"\s+", " ", a.get_text(" ")).strip(" ()").lower()
        if label == "vigência encerrada":
            a.replace_with(LAPSED)
        elif label in ("produção de efeitos", "produção de efeito", "vigência"):
            a.replace_with(f" ({label.capitalize()}) ")
    for sup in soup.find_all("sup"):  # "§ 2<sup>o</sup>" -> "§ 2º"
        if sup.get_text().strip() in ("o", "º", "°"):
            sup.replace_with("º")
    # Mark block boundaries instead of reading each block's text: a stray </font> makes lxml
    # close the <p> early, and the end of the sentence is left outside any block (art. 29, § 5º).
    for el in soup.find_all(BLOCK_TAGS):
        el.insert_before(START)
        el.insert_after(END)
    texts: list[str] = []
    for segment in soup.body.get_text(" ").split(START):
        block, *orphans = segment.split(END)
        for i, piece in enumerate([block, *orphans]):
            # "&#150;" is decoded as the C1 control U+0096; browsers show the cp1252 en dash
            text = re.sub(r"\s+", " ", piece.translate({0x96: "–", 0x97: "—"})).strip()
            text = re.sub(r"(\d)\s+º", r"\1º", text)
            text = re.sub(r"(?<=\w)\s+([.,;:])(?=\s|$)", r"\1", text)  # "<a>art. 130</a> ." -> "art. 130."
            if not text:
                continue
            if text == "ANEXO":  # the annexed tables come after art. 922
                return texts
            # orphan text continues the previous block only if that one stopped mid-sentence
            if i > 0 and texts and not _ends_sentence(texts[-1]):
                texts[-1] += " " + text
            else:
                texts.append(text)
    return texts


def extract() -> list[dict]:
    blocks = _html_blocks()
    start = next(i for i, t in enumerate(blocks) if t.upper() == "TÍTULO I")  # skip the decree
    hierarchy = {"TÍTULO": "", "CAPÍTULO": "", "SEÇÃO": ""}
    articles: list[dict] = []
    pending_name = None  # division whose name comes in the next block
    pending_heading = ""  # unnumbered heading for the next article
    last_key = (0, "")

    cleaned: list[tuple[str, list[str]]] = []
    for raw in blocks[start:]:
        text, annotations = _clean(raw)
        lapsed = LAPSED in text
        text = re.sub(r"\s+", " ", text.replace(LAPSED, "")).strip()
        # Without a word of 3+ letters the block is a leftover of struck text: "A" from
        # "A<strike>rt. 28...</strike>", "019)" from a cut annotation, "§ 3º ." from
        # "§ 3º (Revogado).", or only "(Revogado pela ...)" was left of a struck provision.
        # A bare cross-reference ("art. 422", lower case) is the link left outside a strike.
        # The marker does not count: "VII –" (vetoed inciso) has three letters of its own.
        body = re.sub(r"^(?:[IVXLC]+\s*[-–]|[a-z]\)|§\s*\d+º?)", "", text)
        if re.search(r"[^\W\d_]{3}", body) and not re.fullmatch(r"arts?\.\s*\d+[º\-A-Z]*\s*[.,;]?", text):
            cleaned.append((text, annotations))
        elif lapsed and (not cleaned or cleaned[-1][0] != LAPSED):
            cleaned.append((LAPSED, []))

    named = None  # division whose name was just read; a name may span two blocks

    for i, (text, annotations) in enumerate(cleaned):
        next_text = cleaned[i + 1][0] if i + 1 < len(cleaned) else ""
        if text == LAPSED:
            continue

        if pending_name:
            # the division name comes in the next block (sometimes lower case + CSS uppercase)
            if not (RE_ARTICLE.match(text) or RE_DIVISION.match(text)) and len(text) < 160:
                hierarchy[pending_name] += f" - {text.capitalize()}"
                named, pending_name = pending_name, None
                continue
            pending_name = None

        if named and _is_heading(text, next_text) and (
                text.isupper() or re.search(r"\b(da|de|do|das|dos|e|para)$", hierarchy[named], re.I)):
            # Second line of the division name: "Do Incidente de Desconsideração da" +
            # "Personalidade Jurídica". A heading in sentence case after a complete name is
            # the article's own heading ("Seção IV - Das anotações" + "Anotações na Carteira...").
            hierarchy[named] += f" {text.lower()}"
            named = None
            continue
        named = None

        m = RE_DIVISION.match(text)
        if m:
            # "TíTULO" -> "TÍTULO", "CAPITULO" -> "CAPÍTULO", "SECÇÃO" -> "SEÇÃO"
            level = DIVISION_LEVEL[re.sub(r"[^A-Z]", "", unidecode_upper(m.group(1)))]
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

        if _is_heading(text, next_text):
            # the heading of a lapsed article goes with it ("Gorjetas" before art. 457-A)
            pending_heading = text if next_text != LAPSED else ""
            continue

        m = RE_ARTICLE.match(text)
        if m:
            number, body = m.group(1), m.group(3)
            suffix = f"-{m.group(2)}" if m.group(2) else ""
            key = (int(number), suffix)
            # a number that does not move forward is a citation in the text, not a new article
            if key > last_key:
                last_key = key
                ref = f"art. {_ordinal(number)}{suffix}"
                articles.append({
                    "standard": "CLT", "ref": ref, "number": f"{number}{suffix}",
                    "title": hierarchy["TÍTULO"], "chapter": hierarchy["CAPÍTULO"],
                    "section": hierarchy["SEÇÃO"], "heading": pending_heading,
                    "provisions": [{"ref": ref, "text": f"Art. {_ordinal(number)}{suffix}. {body}"}],
                    "annotations": annotations,
                })
                pending_heading = ""
                continue

        if not articles:
            continue
        article = articles[-1]
        article["annotations"] += annotations

        m = RE_PARAGRAPH.match(text)
        if m:
            number = _ordinal(m.group(1))
            base_seen = any(p["ref"] == f"{article['ref']}, § {number}" for p in article["provisions"])
            suffix, body = _paragraph_suffix(m.group(2), base_seen)
            ref = f"{article['ref']}, § {number}{suffix}"
            article["provisions"].append({"ref": ref, "text": f"§ {number}{suffix} {body}"})
            continue
        m = RE_SOLE_PARAGRAPH.match(text)
        if m:
            ref = f"{article['ref']}, parágrafo único"
            article["provisions"].append({"ref": ref, "text": f"Parágrafo único. {m.group(1)}"})
            continue
        # inciso, alínea or continuation: belongs to the last provision
        article["provisions"][-1]["text"] += "\n" + text

    for article in articles:
        # the same provision twice, word for word (art. 153, parágrafo único): keep one
        seen: set[tuple[str, str]] = set()
        unique = []
        for j, p in enumerate(article["provisions"]):
            # "Parágrafo único. (Revogado)" leaves only its label; the caput stays for _repealed
            label = re.match(r"^(Parágrafo único\.|§ [\dº\-A-Z]+)", p["text"])
            if j > 0 and label and not re.search(r"[^\W\d_]{3}", p["text"][label.end():]):
                continue
            # "§ 2º Revogado." with no parentheses is not an annotation (art. 432, art. 433)
            if j > 0 and label and RE_BARE_REPEAL.fullmatch(p["text"][label.end():]):
                continue
            if (p["ref"], p["text"]) not in seen:
                seen.add((p["ref"], p["text"]))
                unique.append(p)
        article["provisions"] = unique
    return [a for a in articles if not _repealed(a)]


def _repealed(article: dict) -> bool:
    """Article whose caput is empty once annotations are removed (e.g. 'Art. 56 - (Revogado)')."""
    caput = article["provisions"][0]["text"]
    return (len(article["provisions"]) == 1
            and re.fullmatch(r"Art\. [\dº\-A-Z]+\.[\s.;,]*", caput) is not None)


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
