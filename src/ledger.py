"""Ledger de uso de modelos pagos: preço, teto de gasto e registro por chamada.

O custo é calculado com os tokens que a API devolve em `usage`. Confira de tempos em
tempos com o painel de uso da OpenAI; a diferença deve ser só de arredondamento.
"""
from decimal import Decimal

import psycopg
from psycopg.types.json import Jsonb

from src.config import env

# US$ por 1 milhão de tokens: (entrada, saída). Conferido em 2026-12-02.
# Modelo sem preço registrado aqui é recusado: o custo nunca fica sem cálculo.
PRECOS_POR_MILHAO: dict[str, tuple[Decimal, Decimal]] = {
    "text-embedding-3-small": (Decimal("0.02"), Decimal("0")),
}


class OrcamentoExcedido(RuntimeError):
    pass


def custo(modelo: str, tokens_entrada: int, tokens_saida: int = 0) -> Decimal:
    if modelo not in PRECOS_POR_MILHAO:
        raise KeyError(f"Registre o preço de {modelo} em src/ledger.py antes de usá-lo")
    entrada, saida = PRECOS_POR_MILHAO[modelo]
    return (entrada * tokens_entrada + saida * tokens_saida) / Decimal(1_000_000)


def _conectar():
    return psycopg.connect(env("DATABASE_URL"), autocommit=True)


def gasto_total() -> Decimal:
    with _conectar() as conn:
        return conn.execute("select coalesce(sum(custo_usd), 0) from uso_modelo").fetchone()[0]


def verificar_orcamento(custo_estimado: Decimal) -> None:
    orcamento = Decimal(env("ORCAMENTO_USD", "5"))
    gasto = gasto_total()
    if gasto + custo_estimado > orcamento:
        raise OrcamentoExcedido(
            f"Gasto acumulado US$ {gasto:.4f} + estimativa US$ {custo_estimado:.4f} "
            f"passa do orçamento de US$ {orcamento}")


def registrar(operacao: str, modelo: str, tokens_entrada: int, tokens_saida: int = 0,
              execucao: str | None = None, detalhes: dict | None = None) -> Decimal:
    valor = custo(modelo, tokens_entrada, tokens_saida)
    with _conectar() as conn:
        conn.execute(
            """insert into uso_modelo
               (operacao, modelo, tokens_entrada, tokens_saida, custo_usd, execucao, detalhes)
               values (%s, %s, %s, %s, %s, %s, %s)""",
            (operacao, modelo, tokens_entrada, tokens_saida, valor, execucao,
             Jsonb(detalhes or {})))
    return valor
