"""OpenAI embeddings, always going through the usage ledger."""
import numpy as np
import tiktoken
from openai import OpenAI

from src import ledger
from src.config import env

BATCH = 256  # texts per request (the API accepts up to 2048 and 300k tokens)
_enc = tiktoken.get_encoding("cl100k_base")  # tokenizer of the text-embedding-3 models


def model() -> str:
    return env("EMBEDDING_MODEL", "text-embedding-3-small")


def count_tokens(text: str) -> int:
    return len(_enc.encode(text))


def embed(texts: list[str], operation: str, run_id: str | None = None) -> np.ndarray:
    """Return a (len(texts), dimensions) matrix and record each batch in the ledger."""
    name = model()
    ledger.check_budget(ledger.cost(name, sum(count_tokens(t) for t in texts)))

    client = OpenAI(api_key=env("OPENAI_API_KEY"))
    vectors = []
    for start in range(0, len(texts), BATCH):
        batch = texts[start:start + BATCH]
        resp = client.embeddings.create(model=name, input=batch)
        vectors += [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
        ledger.record(operation, name, resp.usage.prompt_tokens,
                      run_id=run_id, details={"texts": len(batch)})
    return np.array(vectors, dtype=np.float32)
