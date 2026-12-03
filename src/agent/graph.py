"""Question-answering agent over the indexed regulations, as an explicit LangGraph graph.

Usage: python -m src.agent.graph ["pergunta"] [--trace]   (no question: interactive)

    START -> retrieve -> model --(tool calls)--> tools -> model ... --(answer)--> finish -> END

- retrieve: searches with the user's literal question before the model acts, presented to
  the model as a search it already made. That first search is the configuration measured in
  the retrieval evaluation (ADR 0009); the model's own rewrites were not measured and
  sometimes lose the answer ("botão de parada de emergência ... vermelho" dropped 12.6.3).
  It also saves the model call that would only decide to search.
- model: the chat model with the tools bound; it searches or answers. On the last allowed
  step the tools are unbound, so the loop always ends with an answer.
- tools: runs search_passages / get_item and records the citation labels it showed.
- finish: checks every citation in the answer against the labels retrieved in this run
  (deterministic, not the model's word). An answer with no valid citation is replaced by
  the refusal: an unsourced legal answer is worse than none.

Every model call goes through the ledger (budget check before, usage recorded after).
"""
import argparse
import operator
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from src import ledger
from src.agent import citations
from src.agent.tools import FIRST_K, TOOLS, run
from src.config import env
from src.index.embeddings import count_tokens
from src.retrieval.vector_search import connect

MAX_STEPS = 6            # model calls per question; the last one cannot call tools
OUTPUT_ESTIMATE = 4000   # output tokens assumed in the budget check (reasoning included)
REFUSAL = ("Não encontrei base nos textos indexados ({sources}) para responder a essa "
           "pergunta com segurança.")

SYSTEM = """You answer questions about Brazilian labour law (CLT) and workplace safety
standards (NRs), using only passages retrieved with your tools. Indexed sources: {sources}.

Rules:
- The first search, with the user's question, is already done. If its passages do not
  answer, search again with the regulation's vocabulary, or fetch a provision a passage refers to with GetItem
  ("conforme o art. 29", "subitem 12.5.1").
- Every statement of what the regulation says ends with its citation, copied exactly from
  the passage labels, one provision per bracket: [CLT, art. 59, § 2º],
  [NR-12, item 12.6.1], [NR-12, Anexo XII, item 1, Berço]. Cite the most specific label
  that supports the statement. Never cite a label you did not receive.
- If the passages are on the question's topic but do not contain the specific requirement
  asked (a colour, a number, a deadline), do not refuse: say that the retrieved provisions
  on the topic do not mention it, cite them, and state what they do require. Never say the
  regulation as a whole does not require it: you have seen only some passages.
- If the passages do not touch the question's topic, or the question is outside these
  sources, answer only: "{refusal}"
- Do not give legal advice beyond the text; when the answer depends on facts not in the
  question, say which.
- Passages under "Disposições gerais" of an annex apply to every item of that annex: use
  them when they add a requirement, an exemption or a scope condition to the item asked
  about, and cite them.
- When the question asks what happens if a duty is not met (fine, penalty, right),
  fetch with GetItem the provisions listed under "Citado por" of the passage that states
  the duty, before answering: the penalty is usually in a provision that cites the duty.
- Answer in Brazilian Portuguese, briefly: the direct answer first, then the details. Do
  not offer further help or ask follow-up questions."""


class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    retrieved: Annotated[set[str], operator.or_]   # citation labels the tools showed
    steps: int


@dataclass
class Answer:
    question: str
    text: str
    valid: list[str] = field(default_factory=list)
    invalid: list[str] = field(default_factory=list)
    refused: bool = False
    steps: int = 0
    tool_calls: list[str] = field(default_factory=list)
    retrieved: set[str] = field(default_factory=set)
    run_id: str = ""
    cost_usd: Decimal = Decimal(0)
    seconds: float = 0.0


def chat_model() -> str:
    return env("CHAT_MODEL", "gpt-6-luna")


def _sources(conn) -> list[str]:
    return [r[0] for r in conn.execute("select id from sources order by id")]


def build(conn, run_id: str, sources: list[str]):
    name = chat_model()
    # Responses API: gpt-5.4-mini only combines tools with reasoning there (ADR 0010).
    llm = ChatOpenAI(model=name, api_key=env("OPENAI_API_KEY"), use_responses_api=True,
                     reasoning={"effort": env("AGENT_REASONING_EFFORT", "low")})
    with_tools = llm.bind_tools(TOOLS)
    refusal = REFUSAL.format(sources=", ".join(sources))
    system = SystemMessage(SYSTEM.format(sources=", ".join(sources), refusal=refusal))

    def model(state: State) -> dict:
        messages = [system, *state["messages"]]
        last_step = state["steps"] + 1 >= MAX_STEPS
        prompt_tokens = sum(count_tokens(m.text) for m in messages)
        ledger.check_budget(ledger.cost(name, prompt_tokens, OUTPUT_ESTIMATE))
        reply = (llm if last_step else with_tools).invoke(messages)
        usage = reply.usage_metadata or {}
        ledger.record("agent_chat", name, usage.get("input_tokens", 0),
                      usage.get("output_tokens", 0), run_id=run_id,
                      details={"step": state["steps"] + 1,
                               "reasoning_tokens": (usage.get("output_token_details") or {})
                               .get("reasoning", 0)},
                      cached_input_tokens=(usage.get("input_token_details") or {})
                      .get("cache_read", 0))
        return {"messages": [reply], "steps": state["steps"] + 1}

    def retrieve(state: State) -> dict:
        question = state["messages"][-1].text
        call = {"name": "SearchPassages", "args": {"query": question}, "id": "call_retrieve",
                "type": "tool_call"}
        text, shown = run(conn, call["name"], call["args"], run_id, FIRST_K)
        return {"messages": [AIMessage("", tool_calls=[call]),
                             ToolMessage(text, tool_call_id=call["id"])],
                "retrieved": shown}

    def tools(state: State) -> dict:
        out, labels = [], set()
        for call in state["messages"][-1].tool_calls:
            text, shown = run(conn, call["name"], call["args"], run_id)
            labels |= shown
            out.append(ToolMessage(text, tool_call_id=call["id"]))
        return {"messages": out, "retrieved": labels}

    def route(state: State) -> str:
        return "tools" if state["messages"][-1].tool_calls else "finish"

    def finish(state: State) -> dict:
        text = state["messages"][-1].text.strip()
        valid, _ = citations.check(text, state["retrieved"])
        if not valid and not text.startswith(refusal[:20]):
            # Unsourced answer: replaced, and the replacement is what the caller sees.
            return {"messages": [AIMessage(refusal, name="finish")]}
        return {}

    graph = StateGraph(State)
    graph.add_node("retrieve", retrieve)
    graph.add_node("model", model)
    graph.add_node("tools", tools)
    graph.add_node("finish", finish)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "model")
    graph.add_conditional_edges("model", route, ["tools", "finish"])
    graph.add_edge("tools", "model")
    graph.add_edge("finish", END)
    return graph.compile(), refusal


def _run_cost(conn, run_id: str) -> Decimal:
    return conn.execute("select coalesce(sum(cost_usd), 0) from model_usage where run_id = %s",
                        [run_id]).fetchone()[0]


def ask(question: str, conn=None) -> tuple[Answer, list[AnyMessage]]:
    own = conn is None
    conn = conn or connect()
    try:
        run_id = str(uuid.uuid4())
        app, refusal = build(conn, run_id, _sources(conn))
        state = app.invoke({"messages": [HumanMessage(question)], "retrieved": set(),
                            "steps": 0})
        text = state["messages"][-1].text.strip()
        valid, invalid = citations.check(text, state["retrieved"])
        calls = [f"{c['name']}({', '.join(f'{k}={v!r}' for k, v in c['args'].items())})"
                 for m in state["messages"] if isinstance(m, AIMessage)
                 for c in m.tool_calls]
        answer = Answer(question, text, valid, invalid, text.startswith(refusal[:20]),
                        state["steps"], calls, state["retrieved"], run_id,
                        _run_cost(conn, run_id))
        return answer, state["messages"]
    finally:
        if own:
            conn.close()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("question", nargs="?")
    p.add_argument("--trace", action="store_true", help="print tool calls and passages")
    a = p.parse_args()
    if a.question:
        _show(a.question, a.trace)
        return
    # Interactive: one connection, a fresh agent run per question (no memory between them).
    print(f"Modelo: {chat_model()}. Pergunte sobre a CLT ou as NRs indexadas; "
          "linha vazia para sair.")
    with connect() as conn:
        while True:
            try:
                question = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not question:
                break
            _show(question, a.trace, conn)


def _show(question: str, trace: bool, conn=None) -> None:
    answer, messages = ask(question, conn)
    if trace:
        for m in messages:
            if isinstance(m, AIMessage) and m.tool_calls:
                for c in m.tool_calls:
                    print(f">> {c['name']} {c['args']}")
            elif isinstance(m, ToolMessage):
                print("   " + m.text[:1500].replace("\n", "\n   ") + "\n")
    print(answer.text)
    print(f"\n[{answer.steps} model calls | tools: {'; '.join(answer.tool_calls) or '-'}]")
    if answer.invalid:
        print(f"[unverified citations: {', '.join(answer.invalid)}]")
    print(f"[valid citations: {len(answer.valid)} | refused: {answer.refused} | "
          f"USD {answer.cost_usd:.5f} | run {answer.run_id}]")


if __name__ == "__main__":
    main()
