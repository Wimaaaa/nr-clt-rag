"""Gera embeddings dos chunks e carrega no Postgres (substitui a carga anterior da norma).

Uso: python -m src.index.load NR-12 [--estrategias estrutural fixo]
"""
import argparse
import json

import psycopg
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from src import ledger
from src.config import DATA_INTERIM, ROOT, env
from src.index.embeddings import contar_tokens, embed, modelo


def _upsert_fonte(conn, norma: str) -> None:
    fontes = json.loads((ROOT / "data" / "fontes.json").read_text(encoding="utf-8"))
    f = next(x for x in fontes if x["id"] == norma)
    conn.execute(
        """insert into fontes (id, titulo, url, versao, vigente_ate, sha256, baixado_em)
           values (%s, %s, %s, %s, %s, %s, %s)
           on conflict (id) do update set titulo = excluded.titulo, url = excluded.url,
             versao = excluded.versao, vigente_ate = excluded.vigente_ate,
             sha256 = excluded.sha256, baixado_em = excluded.baixado_em""",
        (f["id"], f["titulo"], f["url"], f["versao"], f["vigente_ate"], f["sha256"],
         f["baixado_em"]))


def carregar(norma: str, estrategia: str) -> None:
    caminho = DATA_INTERIM / f"chunks-{norma.lower()}-{estrategia}.jsonl"
    chunks = [json.loads(linha) for linha in caminho.open(encoding="utf-8")]
    textos = [c["texto_indexado"] for c in chunks]
    tokens = sum(contar_tokens(t) for t in textos)
    print(f"{norma}/{estrategia}: {len(chunks)} chunks, {tokens:,} tokens, "
          f"estimativa US$ {ledger.custo(modelo(), tokens):.4f}")

    vetores = embed(textos, "embedding_carga", execucao=f"carga-{norma}-{estrategia}")

    with psycopg.connect(env("DATABASE_URL")) as conn:
        register_vector(conn)
        _upsert_fonte(conn, norma)
        conn.execute("delete from chunks where norma = %s and estrategia = %s",
                     (norma, estrategia))
        with conn.cursor() as cur:
            cur.executemany(
                """insert into chunks (estrategia, norma, ref, ordem, hierarquia, titulo_secao,
                       conteudo, texto_indexado, metadata, embedding, embedding_model)
                   values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                [(c["estrategia"], c["norma"], c["ref"], c["ordem"], c["hierarquia"],
                  c["titulo_secao"], c["conteudo"], c["texto_indexado"], Jsonb(c["metadata"]),
                  v, modelo()) for c, v in zip(chunks, vetores)])
    print(f"  carregado. Gasto acumulado no ledger: US$ {ledger.gasto_total():.4f}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("normas", nargs="+")
    p.add_argument("--estrategias", nargs="+", default=["estrutural", "fixo"])
    args = p.parse_args()
    for norma in args.normas:
        for estrategia in args.estrategias:
            carregar(norma, estrategia)


if __name__ == "__main__":
    main()
