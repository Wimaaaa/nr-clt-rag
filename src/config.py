"""Configuration read from the .env file at the repository root."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
# override=True: the project .env wins over system variables with the same name
# (e.g. an OPENAI_API_KEY from another account set in Windows).
load_dotenv(ROOT / ".env", override=True)

DATA_RAW = ROOT / "data" / "raw"
DATA_INTERIM = ROOT / "data" / "interim"
SOURCES_MANIFEST = ROOT / "data" / "sources.json"


def env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if not value:
        raise RuntimeError(f"Set {name} in .env (see .env.example)")
    return value
