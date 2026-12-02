"""Gera chunks a partir dos itens extraídos, em duas estratégias comparáveis.

Uso: python -m src.ingest.chunk NR-12 [CLT ...]
Saída: data/interim/chunks-<norma>-<estrategia>.jsonl

- estrutural: um chunk por item da norma. Itens curtos (< MIN_TOKENS) se juntam ao
  item pai, ou ao chunk anterior da mesma seção; itens longos (> MAX_TOKENS) se dividem
  por alínea/definição, repetindo o caput em cada parte. O texto que vira embedding leva
  o caminho hierárquico (norma > anexo > seção), que é o que diz ao vetor do que o item trata.
- fixo (baseline): janelas de TAMANHO caracteres com SOBREPOSICAO, sobre o mesmo texto
  limpo, sem contexto adicional. Cada chunk registra em `refs` os itens que toca, para que
  a avaliação use o mesmo gabarito nas duas estratégias.
"""
import json
import re
import sys
from dataclasses import asdict, dataclass, field

import numpy as np

from src.config import DATA_INTERIM, ROOT
from src.index.embeddings import contar_tokens

MIN_TOKENS = 30
MAX_TOKENS = 400
ALVO_PARTE = 300
TAMANHO, SOBREPOSICAO = 1000, 120


@dataclass
class Chunk:
    estrategia: str
    norma: str
    ref: str | None
    ordem: int
    hierarquia: str
    titulo_secao: str | None
    conteudo: str
    texto_indexado: str
    metadata: dict = field(default_factory=dict)


def _fonte(norma: str) -> dict:
    fontes = json.loads((ROOT / "data" / "fontes.json").read_text(encoding="utf-8"))
    return next(f for f in fontes if f["id"] == norma)


def _itens(norma: str) -> list[dict]:
    caminho = DATA_INTERIM / f"{norma.lower()}.jsonl"
    return [json.loads(linha) for linha in caminho.open(encoding="utf-8")]


def _conteudo(item: dict) -> str:
    """Texto citável do item, com o número na frente (o glossário já começa pelo termo)."""
    if item["texto"].startswith(item["numero"]):
        return item["texto"]
    return f"{item['numero']} {item['texto']}"


def _contexto(item: dict, fonte: dict) -> list[str]:
    caminho = [fonte["titulo"]]
    if item["bloco"] != "corpo":
        anexo = f"{item['bloco']} - {item['bloco_titulo'].capitalize()}"
        caminho.append(anexo)
        if item["titulo_secao"] and item["titulo_secao"].lower() != item["bloco_titulo"].lower():
            caminho.append(item["titulo_secao"])
    elif item["titulo_secao"]:
        caminho.append(item["titulo_secao"])
    return caminho


def _pai(item: dict) -> str | None:
    if "." not in item["numero"]:
        return None
    numero_pai = item["numero"].rsplit(".", 1)[0]
    return numero_pai if item["bloco"] == "corpo" else f"{item['bloco']}:{numero_pai}"


def _dividir(conteudo: str) -> list[str]:
    """Divide um item longo em partes de até ~ALVO_PARTE tokens, repetindo o caput."""
    linhas = conteudo.split("\n")
    caput, resto = linhas[0], linhas[1:]
    if not resto:  # um parágrafo só: divide por frase
        resto = re.split(r"(?<=[.;])\s+", caput)
        caput = ""
    partes, atual, tam = [], [], 0
    for linha in resto:
        t = contar_tokens(linha)
        if atual and tam + t > ALVO_PARTE:
            partes.append(atual)
            atual, tam = [], 0
        atual.append(linha)
        tam += t
    if atual:
        partes.append(atual)
    return ["\n".join(([caput] if caput else []) + p) for p in partes]


def estrutural(norma: str) -> list[Chunk]:
    fonte = _fonte(norma)
    chunks: list[Chunk] = []
    chunk_do_ref: dict[str, int] = {}

    def novo(item: dict, conteudo: str, **extra) -> int:
        caminho = _contexto(item, fonte)
        chunks.append(Chunk(
            estrategia="estrutural", norma=norma, ref=item["ref"], ordem=len(chunks),
            hierarquia=" > ".join([*caminho, item["numero"]]),
            titulo_secao=item["titulo_secao"], conteudo=conteudo,
            texto_indexado=" > ".join(caminho) + "\n" + conteudo,
            metadata={"refs": [item["ref"]], "bloco": item["bloco"], "pagina": item["pagina"],
                      "alteracoes": item["alteracoes"], "versao": fonte["versao"],
                      "vigente_ate": fonte["vigente_ate"], "url_fonte": fonte["url"], **extra}))
        return len(chunks) - 1

    for item in _itens(norma):
        conteudo = _conteudo(item)
        tokens = contar_tokens(conteudo)

        if tokens < MIN_TOKENS:
            alvo = chunk_do_ref.get(_pai(item) or "")
            anterior = chunks[-1] if chunks else None
            if alvo is None and anterior and anterior.metadata["bloco"] == item["bloco"] \
                    and anterior.titulo_secao == item["titulo_secao"]:
                alvo = len(chunks) - 1
            if alvo is not None and \
                    contar_tokens(chunks[alvo].conteudo) + tokens <= MAX_TOKENS:
                c = chunks[alvo]
                c.conteudo += "\n" + conteudo
                c.texto_indexado += "\n" + conteudo
                c.metadata["refs"].append(item["ref"])
                c.metadata["alteracoes"] += item["alteracoes"]
                chunk_do_ref[item["ref"]] = alvo
                continue

        if tokens > MAX_TOKENS:
            partes = _dividir(conteudo)
            primeiro = None
            for i, parte in enumerate(partes, start=1):
                idx = novo(item, parte, parte=f"{i}/{len(partes)}")
                primeiro = idx if primeiro is None else primeiro
            chunk_do_ref[item["ref"]] = primeiro
        else:
            chunk_do_ref[item["ref"]] = novo(item, conteudo)
    return chunks


def fixo(norma: str) -> list[Chunk]:
    """Baseline: janelas de caracteres sobre o texto limpo, na ordem do documento."""
    fonte = _fonte(norma)
    pedacos, spans, pos = [], [], 0
    bloco = secao = None
    for item in _itens(norma):
        cabecalho = []
        if item["bloco"] != bloco and item["bloco"] != "corpo":
            cabecalho.append(f"{item['bloco'].upper()} - {item['bloco_titulo']}")
        if item["titulo_secao"] != secao and item["titulo_secao"]:
            cabecalho.append(item["titulo_secao"])
        bloco, secao = item["bloco"], item["titulo_secao"]
        for linha in cabecalho:
            pedacos.append(linha)
            pos += len(linha) + 2
        conteudo = _conteudo(item)
        spans.append((pos, pos + len(conteudo), item["ref"]))
        pedacos.append(conteudo)
        pos += len(conteudo) + 2
    texto = "\n\n".join(pedacos)

    chunks, inicio = [], 0
    while inicio < len(texto):
        fim = min(inicio + TAMANHO, len(texto))
        if fim < len(texto):  # recua até o último espaço para não cortar palavra
            espaco = texto.rfind(" ", inicio + TAMANHO - 100, fim)
            fim = espaco if espaco > inicio else fim
        trecho = texto[inicio:fim].strip()
        refs = [ref for a, b, ref in spans if a < fim and b > inicio]
        chunks.append(Chunk(
            estrategia="fixo", norma=norma, ref=None, ordem=len(chunks),
            hierarquia=fonte["titulo"], titulo_secao=None, conteudo=trecho,
            texto_indexado=trecho,
            metadata={"refs": refs, "inicio": inicio, "fim": fim, "versao": fonte["versao"],
                      "vigente_ate": fonte["vigente_ate"], "url_fonte": fonte["url"]}))
        if fim >= len(texto):
            break
        proximo = fim - SOBREPOSICAO
        espaco = texto.find(" ", proximo, fim)
        inicio = espaco + 1 if espaco != -1 else proximo
    return chunks


def salvar(chunks: list[Chunk], norma: str, estrategia: str) -> None:
    destino = DATA_INTERIM / f"chunks-{norma.lower()}-{estrategia}.jsonl"
    with destino.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    tokens = np.array([contar_tokens(c.texto_indexado) for c in chunks])
    p = np.percentile(tokens, [10, 50, 90, 99]).astype(int).tolist()
    print(f"{norma} {estrategia:10} {len(chunks):>5} chunks | tokens p10/p50/p90/p99={p} "
          f"max={tokens.max()} total={tokens.sum():,}")


def main(normas: list[str]) -> None:
    for norma in normas:
        salvar(estrutural(norma), norma, "estrutural")
        salvar(fixo(norma), norma, "fixo")


if __name__ == "__main__":
    main(sys.argv[1:] or ["NR-12"])
