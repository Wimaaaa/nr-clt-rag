"""Busca vetorial (pgvector, distância de cosseno).

Uso: python -m src.retrieval.vetorial "pergunta" [--estrategia fixo] [--normas NR-12] [-k 5]
"""
import argparse
from dataclasses import dataclass

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from src.config import env
from src.index.embeddings import embed


@dataclass
class Resultado:
    id: int
    norma: str
    ref: str | None
    refs: list[str]
    hierarquia: str
    conteudo: str
    score: float


def conectar() -> psycopg.Connection:
    conn = psycopg.connect(env("DATABASE_URL"))
    register_vector(conn)
    return conn


def embed_pergunta(pergunta: str) -> np.ndarray:
    return embed([pergunta], "embedding_consulta")[0]


def buscar_vetorial(conn, vetor: np.ndarray, estrategia: str = "estrutural",
                    normas: list[str] | None = None, k: int = 20) -> list[Resultado]:
    # O índice HNSW devolve os ef_search vizinhos e só depois o WHERE filtra por norma.
    # Com iterative_scan (pgvector >= 0.8), o índice continua buscando até completar k.
    conn.execute("set hnsw.ef_search = 100")
    conn.execute("set hnsw.iterative_scan = relaxed_order")
    filtro, params = "", [vetor, estrategia]
    if normas:
        filtro, params = "and norma = any(%s)", [vetor, estrategia, normas]
    # O parâmetro do vetor aparece duas vezes; a CTE evita enviá-lo em dobro.
    linhas = conn.execute(
        f"""with q as (select %s::vector as v)
            select id, norma, ref, metadata->'refs', hierarquia, conteudo,
                   1 - (embedding <=> q.v) as similaridade
            from chunks, q
            where estrategia = %s {filtro}
            order by embedding <=> q.v
            limit {int(k)}""", params).fetchall()
    return [Resultado(*linha) for linha in linhas]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("pergunta")
    p.add_argument("--estrategia", default="estrutural")
    p.add_argument("--normas", nargs="*")
    p.add_argument("-k", type=int, default=5)
    a = p.parse_args()
    with conectar() as conn:
        for r in buscar_vetorial(conn, embed_pergunta(a.pergunta), a.estrategia, a.normas, a.k):
            refs = r.ref or ", ".join(r.refs[:4]) + ("…" if len(r.refs) > 4 else "")
            print(f"{r.score:.3f}  [{r.norma}, {refs}]  {r.conteudo[:110].replace(chr(10), ' ')}")


if __name__ == "__main__":
    main()
