"""Extrai os itens numerados de uma NR (PDF do MTE) para data/interim/<nr>.jsonl.

Uso: python -m src.ingest.extract_nr NR-12 [NR-10 NR-11]

Uma linha do JSONL por item ("12.38.1", "Anexo VIII:1.1", "Anexo IV:Ação positiva"),
com o texto já limpo. Juntar e dividir itens é papel do chunking, não desta etapa.

Como o texto do PDF é organizado:
- Toda página começa com "Este texto não substitui o publicado no DOU".
- Itens são separados por linha em branco; alíneas a), b)... vêm em linhas seguidas.
- Itens de primeiro nível do bloco (12.6 no corpo, "4." num anexo) com texto curto
  são títulos de seção, não requisitos.
- Anexos começam em "ANEXO VIII da NR-12" + linha de título e reiniciam a numeração.
"""
import json
import re
import sys
from dataclasses import asdict, dataclass, field

import pymupdf

from src.config import DATA_INTERIM, DATA_RAW

CABECALHO = "Este texto não substitui o publicado no DOU"
RE_ANEXO = re.compile(r"^ANEXO\s+([IVXL]+)\s+da\s+NR-?\s?\d+", re.I)
RE_ITEM = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(\S.*)$", re.S)
RE_ALTERACAO = re.compile(
    r"\s*\((?:Alterad[oa]|Incluíd[oa]|Inserid[oa]|Revogad[oa]|Redação dada)[^)]*\)", re.S)
RE_TERMO_GLOSSARIO = re.compile(r"^([A-ZÁÉÍÓÚÂÊÔÃÕÇ][^:]{1,80}):\s")
RE_QUEBRA_LOGICA = re.compile(r"^(?:[a-z]\)|[IVXL]+\s*[-–]|•)")  # alínea, inciso, marcador
TITULO_MAX = 110  # caracteres; acima disso um item de 1º nível é requisito, não título


@dataclass
class Item:
    norma: str
    bloco: str                 # "corpo" ou "Anexo VIII"
    bloco_titulo: str          # título da NR ou do anexo
    numero: str                # "12.38.1", "1.1" ou o termo do glossário
    titulo_secao: str
    pagina: int
    linhas: list[str] = field(default_factory=list)
    alteracoes: list[str] = field(default_factory=list)

    @property
    def ref(self) -> str:
        return self.numero if self.bloco == "corpo" else f"{self.bloco}:{self.numero}"


def _linhas_com_pagina(pdf_path) -> list[tuple[int, str]]:
    doc = pymupdf.open(pdf_path)
    linhas = []
    titulo_pendente = False
    for num, pagina in enumerate(doc, start=1):
        for linha in pagina.get_text().splitlines():
            linha = linha.strip()
            if linha == CABECALHO:
                continue
            # O marcador de anexo e a linha de título seguinte nem sempre têm linha em
            # branco em volta; força cada um a ser um parágrafo próprio.
            if RE_ANEXO.match(linha):
                linhas += [(num, ""), (num, linha), (num, "")]
                titulo_pendente = True
                continue
            if titulo_pendente and linha:
                # títulos de anexo vêm em maiúsculas e podem ocupar mais de uma linha
                if linhas[-1][1] and linhas[-1][1].isupper() and linha.isupper():
                    linhas[-1] = (num, f"{linhas[-1][1]} {linha}")
                    continue
                if linhas[-1][1] and not linha.isupper():
                    linhas.append((num, ""))
                    titulo_pendente = False
                else:
                    linhas.append((num, linha))
                    continue
            linhas.append((num, linha))
        linhas.append((num, ""))  # quebra de página também separa parágrafos
    return linhas


def _paragrafos(linhas):
    """Agrupa linhas em parágrafos (separados por linha em branco).

    Linhas quebradas pelo layout são unidas por espaço; alíneas e incisos ficam em
    linhas próprias, porque essa quebra é lógica e o chunking pode precisar dela.
    """
    atual, pagina = [], None
    for num, linha in linhas:
        if not linha:
            if atual:
                yield pagina, atual
            atual, pagina = [], None
            continue
        if pagina is None:
            pagina = num
        nova_definicao = (atual and atual[-1].endswith(".")
                          and RE_TERMO_GLOSSARIO.match(linha))
        if atual and not RE_QUEBRA_LOGICA.match(linha) and not nova_definicao:
            atual[-1] = _juntar(atual[-1], linha)
        else:
            atual.append(linha)
    if atual:
        yield pagina, atual


def _juntar(a: str, b: str) -> str:
    # palavra hifenizada pelo layout: "equipa-" + "mento"
    if a.endswith("-") and b[:1].islower():
        return a[:-1] + b
    return f"{a} {b}"


def _chave(numero: str) -> tuple[int, ...]:
    return tuple(int(p) for p in numero.split("."))


def extrair(norma: str, pdf_path) -> list[Item]:
    prefixo = norma.split("-")[1].lstrip("0")  # "NR-12" -> "12"
    paragrafos = list(_paragrafos(_linhas_com_pagina(pdf_path)))

    # O corpo começa no último "12.1 ..." antes do primeiro "12.1.1 ..." (pula capa e sumário).
    inicio_item = next(i for i, (_, p) in enumerate(paragrafos)
                       if p[0].startswith(f"{prefixo}.1.1 "))
    inicio = max(i for i in range(inicio_item)
                 if re.match(rf"^{prefixo}\.1\.?\s", paragrafos[i][1][0]))

    titulo_nr = next(p[0] for _, p in paragrafos[:inicio] if p[0].startswith("NR"))
    itens: list[Item] = []
    bloco, bloco_titulo, nivel_titulo = "corpo", titulo_nr, 2
    secao, ultimo, ultimo_era_titulo = "", (), False
    glossario = esperando_titulo_anexo = False

    for pagina, linhas in paragrafos[inicio:]:
        primeira = linhas[0]

        m = RE_ANEXO.match(primeira)
        if m:
            bloco = f"Anexo {m.group(1).upper()}"
            nivel_titulo, ultimo, ultimo_era_titulo = 1, (), False
            esperando_titulo_anexo = True
            continue
        if esperando_titulo_anexo:
            bloco_titulo = primeira
            glossario = "GLOSS" in bloco_titulo.upper()
            secao = bloco_titulo.capitalize()
            esperando_titulo_anexo = False
            continue

        m = RE_ITEM.match(primeira)
        if m and not glossario:
            numero, texto = m.group(1), m.group(2)
            chave = _chave(numero)
            # Número que não avança na sequência é referência no meio do texto
            # ("conforme subitem 12.5.1.1 desta NR"), não um item novo.
            avanca = chave > ultimo or (chave == ultimo and ultimo_era_titulo)
            if bloco == "corpo" and not numero.startswith(f"{prefixo}."):
                avanca = False
            if avanca:
                eh_titulo = (len(chave) == nivel_titulo and len(texto) <= TITULO_MAX
                             and len(linhas) == 1 and not texto.rstrip().endswith((";", ":")))
                ultimo, ultimo_era_titulo = chave, eh_titulo
                if eh_titulo:
                    secao = texto.rstrip(" .")
                    continue
                itens.append(Item(norma, bloco, bloco_titulo, numero, secao, pagina,
                                  [texto, *linhas[1:]]))
                continue

        if glossario:
            for linha in linhas:
                t = RE_TERMO_GLOSSARIO.match(linha)
                anterior_fechou = not itens or itens[-1].bloco != bloco \
                    or itens[-1].linhas[-1].rstrip().endswith((".", ")"))
                if t and anterior_fechou:
                    itens.append(Item(norma, bloco, bloco_titulo, t.group(1).strip(),
                                      "Glossário", pagina, [linha]))
                elif itens and itens[-1].bloco == bloco:
                    itens[-1].linhas[-1] = _juntar(itens[-1].linhas[-1], linha)
            continue

        # Continuação do item anterior (quebra de página, legenda, nota, tabela).
        if itens and itens[-1].bloco == bloco:
            itens[-1].linhas.extend(linhas)

    for item in itens:
        texto = "\n".join(item.linhas)
        item.alteracoes = [a.strip(" ()\n") for a in RE_ALTERACAO.findall(texto)]
        item.linhas = RE_ALTERACAO.sub("", texto).split("\n")
    return itens


def main(normas: list[str]) -> None:
    DATA_INTERIM.mkdir(parents=True, exist_ok=True)
    for norma in normas:
        itens = extrair(norma, DATA_RAW / f"{norma.lower()}.pdf")
        destino = DATA_INTERIM / f"{norma.lower()}.jsonl"
        with destino.open("w", encoding="utf-8") as f:
            for item in itens:
                registro = asdict(item) | {"ref": item.ref, "texto": "\n".join(item.linhas)}
                del registro["linhas"]
                f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        blocos = {}
        for item in itens:
            blocos[item.bloco] = blocos.get(item.bloco, 0) + 1
        print(f"{norma}: {len(itens)} itens -> {destino.name} | " +
              ", ".join(f"{b}={n}" for b, n in blocos.items()))


if __name__ == "__main__":
    main(sys.argv[1:] or ["NR-12"])
