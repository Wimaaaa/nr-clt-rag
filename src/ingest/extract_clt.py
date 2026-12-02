"""Extrai os artigos vigentes da CLT (HTML compilado do Planalto) para data/interim/clt.jsonl.

Uso: python -m src.ingest.extract_clt

Uma linha por artigo, com a hierarquia (título, capítulo, seção) e a lista de
dispositivos: o caput e cada parágrafo, cada um com seus incisos e alíneas.

Como o HTML do Planalto é organizado:
- Sem charset declarado; o conteúdo é windows-1252.
- Redações revogadas ficam no texto dentro de <strike>, ao lado da redação vigente.
  Removê-las é obrigatório: senão o RAG cita lei revogada.
- Cada dispositivo é um <p>. Divisões vêm como "CAPÍTULO II" e o nome no <p> seguinte.
- Anotações como "(Redação dada pela Lei nº 13.467, de 2017)" e "(Vigência)" ficam
  no meio do texto; vão para os metadados.
- Antes da CLT vem o decreto-lei que a aprova, com seus próprios arts. 1º e 2º.
"""
import json
import re

from bs4 import BeautifulSoup

from src.config import DATA_INTERIM, DATA_RAW

# re.I: o Planalto escreve "TíTULO VI" (í minúsculo) e deixa a caixa alta para o CSS.
RE_DIVISAO = re.compile(r"^(TÍTULO|CAPÍTULO|SEÇÃO)\s+([IVXLC]+(?:-[A-Z])?)\b\.?\s*(.*)$", re.I)
BLOCOS = ["p", "h1", "h2", "h3", "h4", "h5", "h6"]  # nomes de divisões às vezes vêm em <h5>
# [\s.]*: a fonte tem erros como "Art. . 154" (arts. 154, 177, 180, 183, 188, 197, 402)
RE_ARTIGO = re.compile(r"^Art\.[\s.]*(\d+)(?:\s*[oº°](?=[\s.\-–]))?(-[A-Z])?\s*[.\-–]*\s*(.*)$", re.S)
RE_PARAGRAFO = re.compile(r"^§\s*(\d+)(?:\s*[oº°](?=[\s.\-–]))?\s*[.\-–]*\s*(.*)$", re.S)
RE_UNICO = re.compile(r"^Parágrafo\s+único\s*[.\-–:]*\s*(.*)$", re.S | re.I)
RE_ANOTACAO = re.compile(
    r"\s*\((?:Redação dada|Incluíd[oa]|Acrescentad[oa]|Renumerad[oa]|Revogad[oa]|Vide|"
    r"Vigência|Produção de efeito|Regulamento|Expressão|Execução suspensa|Declarad)[^()]*"
    r"(?:\([^()]*\)[^()]*)*\)", re.I)


def _ordinal(n: str) -> str:
    """Convenção da legislação: ordinal até 9 (art. 9º), cardinal a partir de 10 (art. 10)."""
    return f"{n}º" if int(n) < 10 else n


def _limpar(texto: str) -> tuple[str, list[str]]:
    anotacoes = [a.strip(" ()") for a in RE_ANOTACAO.findall(texto)]
    texto = RE_ANOTACAO.sub("", texto)
    return re.sub(r"\s+", " ", texto).strip(), anotacoes


def _paragrafos_html() -> list[str]:
    html = (DATA_RAW / "clt.htm").read_bytes().decode("cp1252")
    soup = BeautifulSoup(html, "lxml")
    # Texto revogado aparece riscado de dois jeitos: tag <strike> ou CSS line-through.
    for riscado in soup.find_all(["strike", "s", "del"]):
        riscado.decompose()
    for riscado in soup.find_all(style=lambda s: s and "line-through" in s.replace(" ", "")):
        riscado.decompose()
    for sup in soup.find_all("sup"):  # "§ 2<sup>o</sup>" -> "§ 2º"
        if sup.get_text().strip() in ("o", "º", "°"):
            sup.replace_with("º")
    textos = []
    for el in soup.find_all(BLOCOS):
        if el.find(BLOCOS):  # elemento com blocos dentro: o texto vem dos filhos
            continue
        texto = re.sub(r"\s+", " ", el.get_text(" ")).strip()
        texto = re.sub(r"(\d)\s+º", r"\1º", texto)
        if texto == "ANEXO":  # depois do art. 922 vêm os quadros anexos
            break
        if texto:
            textos.append(texto)
    return textos


def extrair() -> list[dict]:
    paragrafos = _paragrafos_html()
    inicio = next(i for i, t in enumerate(paragrafos) if t.upper() == "TÍTULO I")  # pula o decreto-lei de aprovação
    hierarquia = {"TÍTULO": "", "CAPÍTULO": "", "SEÇÃO": ""}
    artigos: list[dict] = []
    nome_pendente = None  # divisão cujo nome vem no próximo <p>
    ultima_chave = (0, "")

    for bruto in paragrafos[inicio:]:
        texto, anotacoes = _limpar(bruto)
        if not texto:
            continue  # sobrou só "(Revogado pela ...)" de um dispositivo riscado

        if nome_pendente:
            # o nome da divisão vem no bloco seguinte (às vezes em caixa baixa + CSS uppercase)
            if not (RE_ARTIGO.match(texto) or RE_DIVISAO.match(texto)) and len(texto) < 160:
                hierarquia[nome_pendente] += f" - {texto.capitalize()}"
                nome_pendente = None
                continue
            nome_pendente = None

        m = RE_DIVISAO.match(texto)
        if m:
            nivel = m.group(1).upper()  # "TíTULO" -> "TÍTULO", "Seção" -> "SEÇÃO"
            hierarquia[nivel] = f"{nivel.capitalize()} {m.group(2)}"
            if m.group(3):
                hierarquia[nivel] += f" - {m.group(3).capitalize()}"
            else:
                nome_pendente = nivel
            # uma divisão nova zera as inferiores
            niveis = list(hierarquia)
            for inferior in niveis[niveis.index(nivel) + 1:]:
                hierarquia[inferior] = ""
            continue

        m = RE_ARTIGO.match(texto)
        if m:
            numero, sufixo, corpo = m.group(1), m.group(2) or "", m.group(3)
            chave = (int(numero), sufixo)
            # número que não avança é citação dentro do texto, não artigo novo
            if chave > ultima_chave:
                ultima_chave = chave
                ref = f"art. {_ordinal(numero)}{sufixo}"
                artigos.append({
                    "norma": "CLT", "ref": ref, "numero": f"{numero}{sufixo}",
                    "titulo": hierarquia["TÍTULO"], "capitulo": hierarquia["CAPÍTULO"],
                    "secao": hierarquia["SEÇÃO"],
                    "dispositivos": [{"ref": ref, "texto": f"Art. {_ordinal(numero)}{sufixo}. {corpo}"}],
                    "anotacoes": anotacoes,
                })
                continue

        if not artigos:
            continue
        artigo = artigos[-1]
        artigo["anotacoes"] += anotacoes

        m = RE_PARAGRAFO.match(texto)
        if m:
            ref = f"{artigo['ref']}, § {_ordinal(m.group(1))}"
            artigo["dispositivos"].append({"ref": ref, "texto": f"§ {_ordinal(m.group(1))} {m.group(2)}"})
            continue
        m = RE_UNICO.match(texto)
        if m:
            ref = f"{artigo['ref']}, parágrafo único"
            artigo["dispositivos"].append({"ref": ref, "texto": f"Parágrafo único. {m.group(1)}"})
            continue
        # inciso, alínea ou continuação: pertence ao último dispositivo
        artigo["dispositivos"][-1]["texto"] += "\n" + texto

    # Depois do último artigo vêm quadros anexos; não são dispositivos.
    ultimo = artigos[-1]["dispositivos"][-1]
    ultimo["texto"] = ultimo["texto"].split("\nQUADRO")[0]
    return [a for a in artigos if not _revogado(a)]


def _revogado(artigo: dict) -> bool:
    """Artigo cujo caput ficou vazio depois de tirar as anotações (ex.: 'Art. 56 - (Revogado)')."""
    caput = artigo["dispositivos"][0]["texto"]
    return len(artigo["dispositivos"]) == 1 and re.fullmatch(r"Art\. [\dº\-A-Z]+\.\s*", caput) is not None


def main() -> None:
    artigos = extrair()
    DATA_INTERIM.mkdir(parents=True, exist_ok=True)
    destino = DATA_INTERIM / "clt.jsonl"
    with destino.open("w", encoding="utf-8") as f:
        for a in artigos:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    titulos = {}
    for a in artigos:
        titulos[a["titulo"]] = titulos.get(a["titulo"], 0) + 1
    print(f"CLT: {len(artigos)} artigos -> {destino.name}")
    for t, n in titulos.items():
        print(f"  {n:>4}  {t}")


if __name__ == "__main__":
    main()
