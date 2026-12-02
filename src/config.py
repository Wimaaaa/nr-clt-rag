"""Configuração lida do .env na raiz do repositório."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
# override=True: o .env do projeto prevalece sobre variáveis do sistema com o mesmo nome
# (ex.: uma OPENAI_API_KEY de outra conta definida no Windows).
load_dotenv(ROOT / ".env", override=True)

DATA_RAW = ROOT / "data" / "raw"
DATA_INTERIM = ROOT / "data" / "interim"


def env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if not value:
        raise RuntimeError(f"Defina {name} no .env (veja .env.example)")
    return value
