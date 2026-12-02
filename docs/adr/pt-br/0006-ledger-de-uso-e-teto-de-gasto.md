# ADR 0006: Ledger de uso de modelos e teto de gasto

- **Status:** aceita
- **Data:** 2026-12-02

## Contexto

O projeto chama modelos pagos (embeddings agora; modelo de chat no agente e na avaliação).
O orçamento é pessoal (US$ 5 de crédito) e o uso deve ser auditável: quanto custou cada carga,
cada rodada de avaliação, cada pergunta.

## Decisão

- Tabela `model_usage`: uma linha por requisição ou lote, com operação, modelo, tokens de
  entrada e saída, custo em US$, identificador da execução e detalhes.
- Custo calculado com os tokens que **a API devolve** (`usage`), pela tabela de preços em
  `src/ledger.py`. Modelo sem preço registrado é recusado.
- **Teto:** antes de chamar, estimar o custo localmente (tiktoken) e recusar se
  `gasto acumulado + estimativa > BUDGET_USD`.
- O registro usa conexão própria em autocommit: o gasto fica anotado mesmo se a operação que o
  originou falhar depois (a API cobra de qualquer jeito).
- Relatório: `python -m scripts.usage`.

## Alternativas consideradas

- **Só o painel de uso da OpenAI:** não separa por operação nem por execução e não impede
  gasto antes de acontecer.
- **Arquivo local (CSV/JSONL):** mais simples, mas fica fora do banco que já guarda o resto e
  não serve a outra máquina.
- **Limite de gasto no projeto da OpenAI:** complementar; protege a conta, não informa o uso.

## Consequências

- Os preços estão no código e precisam ser revistos quando a OpenAI mudar a tabela.
- A estimativa local de embeddings bateu exatamente com o cobrado (244.421 tokens na carga
  da NR-12), porque o tokenizador é o mesmo. Para modelos de chat, a estimativa de saída é
  um teto, não um valor exato.
- `cost_usd` é `numeric(16, 10)`: com 6 casas decimais, o embedding de uma pergunta
  (cerca de 16 tokens, US$ 0,00000032) era arredondado para zero (migração 002).
- `src/config.py` carrega o `.env` com `override=True`: uma `OPENAI_API_KEY` definida no
  sistema (de outra conta) não pode ser usada por engano.
