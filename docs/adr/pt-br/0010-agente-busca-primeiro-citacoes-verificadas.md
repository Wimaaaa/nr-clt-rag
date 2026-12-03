# ADR 0010: Agente com grafo de busca primeiro, duas ferramentas e citações verificadas

- **Status:** aceita
- **Data:** 2026-12-03

## Contexto

A fase 7 transforma a busca em respostas. As respostas precisam citar o dispositivo em que se
apoiam, as citações precisam ser verificáveis, e o agente precisa recusar quando o texto
indexado não cobre a pergunta. A busca padrão (ADR 0009) põe o dispositivo esperado no top 5
em 33 das 37 perguntas da avaliação e no top 10 em 35. Duas lacunas conhecidas: uma pergunta
que só nomeia uma referência devolve ruído depois do chunk fixado, e perguntas de dois saltos
(o art. 29 cria o dever; o art. 29-A, que o cita, fixa a multa) falham com chunks
estruturais.

## Decisão

`src/agent/graph.py`, um grafo LangGraph explícito:

    START -> retrieve -> model --(chamadas de ferramenta)--> tools -> model ... --(resposta)--> finish -> END

- **Modelo:** `gpt-5.4-mini` (`CHAT_MODEL`), pela Responses API, com esforço de raciocínio
  baixo (`AGENT_REASONING_EFFORT`). Na Chat Completions, este modelo recusa ferramentas
  junto com raciocínio. Preço registrado no ledger, com entrada em cache
  (US$ 0,75 / 4,50 / 0,075 por milhão de tokens).
- **retrieve:** a pergunta literal do usuário vai para `search()` (vetor + atalho, ADR 0009)
  com k = 10 antes de o modelo agir. O resultado chega ao modelo como uma busca que ele já
  fez.
- **Ferramentas:** `SearchPassages` (a mesma busca, k = 5, para as reformulações do próprio
  modelo) e `GetItem` (um dispositivo por referência, com fallback para os filhos). Toda
  passagem mostra seus rótulos citáveis e uma linha **"Citado por"**: os dispositivos cujo
  texto a menciona, achados por regex na hora da consulta (`ref_lookup.citing`), só os
  rótulos.
- **Citações:** um rótulo por colchete, `[CLT, art. 59, § 2º]`,
  `[NR-12, Anexo XII, item 1, Berço]` (`src/agent/citations.py`). O nó `finish` confere
  cada citação contra os rótulos que as ferramentas mostraram nesta execução. Uma citação
  abaixo do nível indexado (`, alínea f`, `, a)`, `, inciso II`) é válida quando o pai foi
  recuperado, e é registrada como o pai.
- **Recusa:** o prompt pede uma recusa fixa quando as passagens não tocam o tema, e "os
  dispositivos recuperados não mencionam isso" quando tratam do tema mas não trazem o
  detalhe perguntado. Uma resposta sem nenhuma citação válida é trocada pela recusa no
  código.
- **No máximo 6 chamadas ao modelo** por pergunta; a última não tem ferramentas, então o
  laço sempre termina com uma resposta. Cada chamada passa pela checagem de teto e fica
  registrada no ledger.

## Alternativas consideradas

- **Deixar o modelo fazer a primeira busca** (ReAct puro): ele reescreve a pergunta, e as
  reescritas nunca foram avaliadas. "botão de parada de emergência precisa ser vermelho?"
  põe o 12.6.3 em primeiro como está escrita; duas reescritas do modelo o perderam, e o
  agente recusou. Também custa uma chamada a mais por pergunta. Medido abaixo: citou 0,95,
  mas em perguntas diferentes, com 2 citações inválidas e 2,0 chamadas.
- **Primeira busca com k = 5:** o modelo raramente busca de novo quando já tem passagens
  plausíveis, então a citação ficou presa ao recall@5 (0,89). k = 10 acrescenta uns 850
  tokens de entrada (US$ 0,0006) e traz as respostas que estavam nas posições 6 e 8.
- **`create_react_agent` pronto:** mais curto, mas esconde onde entram a busca primeiro, o
  limite de passos, o ledger e a checagem de citações.
- **Checagem de citações só pelo prompt:** "não cite o que não leu" não é verificável; o
  conjunto de rótulos é. A checagem achou 2 citações inválidas na primeira rodada, as duas
  com alínea.
- **Proibir alíneas nas citações:** pioraria as respostas para acomodar uma limitação do
  índice; validar pelo pai mantém a precisão e confere o que dá para conferir.
- **Uma terceira ferramenta `find_citing`, ou uma tabela de referências reversas:** a linha
  "Citado por" põe as referências reversas diante do modelo sem que ele precise pensar em
  chamar algo, e um regex sobre uns 2 mil chunks leva milissegundos, sem tabela para manter
  sincronizada.
- **Esforço de raciocínio médio:** também não seguiu o "Citado por" na pergunta de dois
  saltos (0 de 3), a um custo maior.

## Consequências

Avaliação do agente (`python -m src.eval.agent_run --save eval/agent_results.md`): as 37
perguntas da busca mais 5 fora do escopo (`eval/out_of_scope.jsonl`). *Recuperou* quer dizer
que um ref esperado estava entre as passagens que o agente leu. *Citou* quer dizer que um ref
esperado está entre as citações válidas da resposta.

| versão | recuperou | citou | citações inválidas | recusas fora do escopo | chamadas ao modelo | US$ / pergunta |
|---|---|---|---|---|---|---|
| modelo faz a primeira busca | 0,95 | 0,95 | 2 | 5 / 5 | 2,0 | 0,0028 |
| busca primeiro, k = 5 | 0,89 | 0,89 | 1 | 4 / 5 | 1,0 | 0,0021 |
| busca primeiro, k = 10 | 0,95 | 0,92 | 1 | 5 / 5 | 1,0 | 0,0029 |
| **+ alínea pelo pai, "Citado por" nas passagens** | **0,95** | **0,95** | **0** | **5 / 5** | **1,0** | **0,0029** |

- Falhas: `nr12-guards` (busca, conhecida desde a ADR 0008) e `clt-admission-not-recorded`.
  Na segunda, a passagem do art. 29 mostra "Citado por: art. 29-A" e o art. 47 é
  recuperado, mas o modelo responde com o § 3º (auto de infração) e não busca a multa. É
  limite de síntese, não de busca, e o conjunto de perguntas é pequeno demais para ajustar
  um prompt a uma pergunta só.
- Uma rodada por pergunta: a saída do modelo varia, então uma pergunta pode trocar de
  resultado entre rodadas. A pergunta da escada citou certo em 1 de 3 rodadas antes de as
  alíneas serem validadas pelo pai.
- Cada pergunta custa cerca de 2.100 tokens de entrada e 130 de saída, e leva cerca de 4 s.
  O cache cobre 7% da entrada: com uma chamada por pergunta, só o prompt de sistema e os
  schemas das ferramentas se repetem.
- As referências reversas são textuais: "art. 29 desta Consolidação" é achado, e também uma
  menção no contexto de outra lei. Itens de anexo são buscados só dentro do próprio anexo.
- A recusa nomeia as fontes indexadas (lidas de `sources`), então NR-10 e NR-11 entram no
  escopo quando forem carregadas.
