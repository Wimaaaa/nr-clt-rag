# nr-clt-rag

Assistente de RAG sobre normas de segurança do trabalho (NR-10, NR-11, NR-12) e a CLT, com
chunking estrutural, busca híbrida (pgvector + full-text do Postgres, RRF) e respostas citadas.
Projeto pessoal; só fontes públicas.

## Onde ler

- Estado, pendências e próximo passo: [`docs/plano.md`](docs/plano.md). Comece por aqui.
- Decisões e alternativas: [`docs/adr/`](docs/adr/README.md).

## Comandos

Python 3.12, ambiente em `.venv` (`.venv/Scripts/python` no Windows).
No Windows, defina `PYTHONIOENCODING=utf-8` para ver acentos no console.

```bash
python -m scripts.apply_schema          # aplica sql/schema.sql (idempotente)
python -m src.ingest.download           # baixa as fontes, atualiza data/fontes.json
python -m src.ingest.extract_nr NR-12   # PDF -> data/interim/nr-12.jsonl
python -m src.ingest.extract_clt        # HTML -> data/interim/clt.jsonl
python -m src.ingest.chunk NR-12        # itens -> chunks estrutural e fixo
python -m src.index.load NR-12          # embeddings + carga (passa pelo ledger)
python -m src.retrieval.vetorial "pergunta" [--estrategia fixo] [--normas NR-12]
python -m scripts.uso                   # gasto por operação e modelo
```

## Regras

- Segredos só no `.env` (fora do git); `.env.example` sem valores.
- Toda chamada a modelo pago passa por `src/ledger.py` (preço registrado e teto de gasto).
- Indexar só texto vigente; redação revogada nunca entra no índice (ADR 0004).
- Depois de mudar um extrator, inspecione a saída (contagens por bloco, maiores e menores
  itens, duplicados). Erro de extração não gera exceção, gera resposta pior.
- Commits direto na `main`.
- Uma decisão nova com alternativas reais vira ADR; o estado vai em `docs/plano.md`.
