"""Baixa os textos oficiais para data/raw/ e registra hash e data em data/fontes.json.

Uso: python -m src.ingest.download
Versões conferidas nas páginas do MTE em 2026-12-02.
"""
import hashlib
import json
from datetime import datetime, timezone

import httpx

from src.config import DATA_RAW, ROOT

_MTE = ("https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/participacao-social/"
        "conselhos-e-orgaos-colegiados/comissao-tripartite-partitaria-permanente/"
        "normas-regulamentadora/normas-regulamentadoras-vigentes")

FONTES = [
    {
        "id": "NR-10",
        "titulo": "NR-10 - Segurança em instalações e serviços em eletricidade",
        "url": _MTE.replace("normas-regulamentadora/normas-regulamentadoras-vigentes",
                            "arquivos/normas-regulamentadoras") + "/nr-10-atualizada-2019-1.pdf",
        "arquivo": "nr-10.pdf",
        "versao": "Portaria SEPRT nº 915/2019",
        # Substituída pela Portaria MTE nº 737/2026, que entra em vigor em 2027-06-01.
        "vigente_ate": "2027-05-31",
    },
    {
        "id": "NR-11",
        "titulo": "NR-11 - Transporte, movimentação, armazenagem e manuseio de materiais",
        "url": f"{_MTE}/nr-11-atualizada-2016.pdf",
        "arquivo": "nr-11.pdf",
        "versao": "Portaria MTPS nº 505/2016",
        "vigente_ate": None,
    },
    {
        "id": "NR-12",
        "titulo": "NR-12 - Segurança no trabalho em máquinas e equipamentos",
        "url": f"{_MTE}/nr-12-atualizada-2025.pdf",
        "arquivo": "nr-12.pdf",
        "versao": "Portaria MTE nº 344/2024",
        "vigente_ate": None,
    },
    {
        "id": "CLT",
        "titulo": "Consolidação das Leis do Trabalho (Decreto-Lei nº 5.452/1943)",
        "url": "https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452.htm",
        "arquivo": "clt.htm",
        "versao": "texto compilado do Planalto",
        "vigente_ate": None,
    },
]

MANIFESTO = ROOT / "data" / "fontes.json"


def main() -> None:
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    manifesto = []
    with httpx.Client(follow_redirects=True, timeout=120,
                      headers={"User-Agent": "Mozilla/5.0 (nr-clt-rag)"}) as client:
        for fonte in FONTES:
            resp = client.get(fonte["url"])
            resp.raise_for_status()
            (DATA_RAW / fonte["arquivo"]).write_bytes(resp.content)
            registro = {
                **fonte,
                "sha256": hashlib.sha256(resp.content).hexdigest(),
                "bytes": len(resp.content),
                "content_type": resp.headers.get("content-type"),
                "baixado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            manifesto.append(registro)
            print(f"{fonte['id']:6} {registro['bytes']:>9,} bytes  {registro['sha256'][:12]}")
    MANIFESTO.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Manifesto: {MANIFESTO.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
