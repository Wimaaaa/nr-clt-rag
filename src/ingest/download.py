"""Download the official texts into data/raw/ and record hash and date in data/sources.json.

Usage: python -m src.ingest.download
Versions checked on the MTE pages on 2026-12-02 (see ADR 0004).
"""
import hashlib
import json
import re
from datetime import datetime, timezone

import httpx

from src.config import DATA_RAW, ROOT, SOURCES_MANIFEST

_MTE = ("https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/participacao-social/"
        "conselhos-e-orgaos-colegiados/comissao-tripartite-partitaria-permanente/"
        "normas-regulamentadora/normas-regulamentadoras-vigentes")
_MTE_FILES = _MTE.replace("normas-regulamentadora/normas-regulamentadoras-vigentes",
                          "arquivos/normas-regulamentadoras")

# Titles stay in Portuguese: they are the official names and appear in citations.
SOURCES = [
    {
        "id": "NR-10",
        "title": "NR-10 - Segurança em instalações e serviços em eletricidade",
        "url": f"{_MTE_FILES}/nr-10-atualizada-2019-1.pdf",
        "file": "nr-10.pdf",
        "version": "Portaria SEPRT nº 915/2019",
        # Superseded by Portaria MTE nº 737/2026, in force from 2027-06-01.
        "valid_until": "2027-05-31",
    },
    {
        "id": "NR-11",
        "title": "NR-11 - Transporte, movimentação, armazenagem e manuseio de materiais",
        "url": f"{_MTE}/nr-11-atualizada-2016.pdf",
        "file": "nr-11.pdf",
        "version": "Portaria MTPS nº 505/2016",
        "valid_until": None,
    },
    {
        "id": "NR-12",
        "title": "NR-12 - Segurança no trabalho em máquinas e equipamentos",
        "url": f"{_MTE}/nr-12-atualizada-2025.pdf",
        "file": "nr-12.pdf",
        "version": "Portaria MTE nº 344/2024",
        "valid_until": None,
    },
    {
        "id": "CLT",
        "title": "Consolidação das Leis do Trabalho (Decreto-Lei nº 5.452/1943)",
        "url": "https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452.htm",
        "file": "clt.htm",
        "version": "texto compilado do Planalto",
        "valid_until": None,
    },
]


def content_hash(content: bytes, file: str) -> str:
    """SHA-256 of the content that matters: for HTML, without <script> elements.

    Planalto's load balancer (F5) injects a <script id="f5_cspm"> with a random token into
    every response, so the raw bytes change between two downloads seconds apart. Hashing the
    extracted text instead would change the hash whenever the extractor changes.
    """
    if file.endswith((".htm", ".html")):
        content = re.sub(rb"<script\b.*?</script>", b"", content, flags=re.S | re.I)
    return hashlib.sha256(content).hexdigest()


def main() -> None:
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    manifest = []
    with httpx.Client(follow_redirects=True, timeout=120,
                      headers={"User-Agent": "Mozilla/5.0 (nr-clt-rag)"}) as client:
        for source in SOURCES:
            resp = client.get(source["url"])
            resp.raise_for_status()
            (DATA_RAW / source["file"]).write_bytes(resp.content)
            entry = {
                **source,
                "sha256": content_hash(resp.content, source["file"]),
                "bytes": len(resp.content),
                "content_type": resp.headers.get("content-type"),
                "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            manifest.append(entry)
            print(f"{source['id']:6} {entry['bytes']:>9,} bytes  {entry['sha256'][:12]}")
    SOURCES_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                encoding="utf-8")
    print(f"Manifest: {SOURCES_MANIFEST.relative_to(ROOT)}")


def load_manifest() -> list[dict]:
    return json.loads(SOURCES_MANIFEST.read_text(encoding="utf-8"))


def get_source(source_id: str) -> dict:
    return next(s for s in load_manifest() if s["id"] == source_id)


if __name__ == "__main__":
    main()
