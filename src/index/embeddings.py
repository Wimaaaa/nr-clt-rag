"""Geração de embeddings com a OpenAI, sempre passando pelo ledger."""
from decimal import Decimal

import numpy as np
import tiktoken
from openai import OpenAI

from src import ledger
from src.config import env

LOTE = 256  # textos por requisição (a API aceita até 2048 e 300 mil tokens)
_enc = tiktoken.get_encoding("cl100k_base")  # tokenizador dos modelos text-embedding-3


def modelo() -> str:
    return env("EMBEDDING_MODEL", "text-embedding-3-small")


def contar_tokens(texto: str) -> int:
    return len(_enc.encode(texto))


def embed(textos: list[str], operacao: str, execucao: str | None = None) -> np.ndarray:
    """Devolve uma matriz (len(textos), dimensões) e registra cada lote no ledger."""
    nome = modelo()
    estimativa = ledger.custo(nome, sum(contar_tokens(t) for t in textos))
    ledger.verificar_orcamento(estimativa)

    cliente = OpenAI(api_key=env("OPENAI_API_KEY"))
    vetores, total = [], Decimal(0)
    for inicio in range(0, len(textos), LOTE):
        lote = textos[inicio:inicio + LOTE]
        resp = cliente.embeddings.create(model=nome, input=lote)
        vetores += [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
        total += ledger.registrar(operacao, nome, resp.usage.prompt_tokens,
                                  execucao=execucao, detalhes={"textos": len(lote)})
    return np.array(vetores, dtype=np.float32)
