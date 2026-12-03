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

- **Modelo:** `gpt-6-luna` (`CHAT_MODEL`), pela Responses API, com esforço de raciocínio
  baixo (`AGENT_REASONING_EFFORT`). Preço registrado no ledger, com entrada em cache
  (US$ 0,10 / 0,50 / 0,01 por milhão de tokens). O grafo foi construído e ajustado com o
  `gpt-5.4-mini`, que na Chat Completions recusa ferramentas junto com raciocínio; a troca
  está medida abaixo.
- **retrieve:** a pergunta literal do usuário vai para `search()` (vetor + atalho, ADR 0009)
  com k = 10 antes de o modelo agir. O resultado chega ao modelo como uma busca que ele já
  fez.
- **Ferramentas:** `SearchPassages` (a mesma busca, k = 5, para as reformulações do próprio
  modelo) e `GetItem` (um dispositivo por referência, com fallback para os filhos). Toda
  passagem mostra seus rótulos citáveis e uma linha **"Citado por"**: os dispositivos cujo
  texto a menciona, achados por regex na hora da consulta (`ref_lookup.citing`), só os
  rótulos.
- **Disposições gerais de anexo:** quando as passagens vêm de um anexo com várias seções
  (Anexos VI, VII, VIII, X), a primeira seção dele (disposições gerais, de 430 a 780
  tokens) é acrescentada depois das passagens, com rótulos citáveis
  (`tools.annex_general`). O Anexo X, item 1.3, dispensa da parada de emergência as
  máquinas do anexo cujos itens não a exigem; uma busca por "máquina prato rotativo" nunca
  traz esse item. Excluídos: anexos de seção única (sem parte geral separada) e as
  definições do Anexo XII (uns 2 mil tokens, recuperadas uma a uma).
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
- **Disposições gerais do anexo no texto indexado de cada chunk** (como o caminho
  hierárquico): todo vetor do anexo carregaria uns 600 tokens do mesmo texto, deixando as
  máquinas do anexo parecidas para a busca, justamente a precisão que a ADR 0003 mediu.
  Acrescentadas na hora da resposta, onde custam tokens mas não ranking.
- **Manter o `gpt-5.4-mini`:** a mesma taxa de citação a cerca de 6,5 vezes o custo por
  chamada (tabela abaixo). Lado a lado em 7 perguntas, ele citou uma vez o art. 59 para uma
  afirmação sobre motoristas profissionais que o art. 59 não faz; o `gpt-6-luna` citou o
  art. 61, § 2º na afirmação equivalente.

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
| + alínea pelo pai, "Citado por" nas passagens | 0,95 | 0,95 | 0 | 5 / 5 | 1,0 | 0,0029 |

As linhas acima são do `gpt-5.4-mini`. Comparação de modelos no grafo final
(`agent_run --model`; custo por chamada sem cache, porque uma rodada repetida é cobrada quase
toda pelo preço de cache):

| modelo | rodadas: citou | citações inválidas | recusas fora do escopo | chamadas ao modelo | US$ / chamada | s / pergunta |
|---|---|---|---|---|---|---|
| `gpt-5.4-mini` | 0,95, 0,95 | 0, 0 | 5/5, 5/5 | 1,0 | 0,0023 | 2,8 |
| **`gpt-6-luna`** | **0,95, 0,97, 0,97** | **0, 0, 0** | **5/5 em todas** | **1,1** | **0,00035** | **2,7** |

- O `gpt-6-luna` buscou a multa do art. 29-A pelo "Citado por" nas suas rodadas, então sua
  única falha constante é o `nr12-guards` (busca, conhecida desde a ADR 0008). Ele quase não
  usa tokens de raciocínio no esforço baixo (2 por chamada em média, contra 28). Um deslize
  de redação observado: "pode lavrar" onde o art. 29, § 3º diz "acarretará".
- Com o `gpt-5.4-mini`, o `clt-admission-not-recorded` em geral falhava: a passagem do
  art. 29 mostra "Citado por: art. 29-A" e o art. 47 é recuperado, mas o modelo respondia
  com o § 3º (auto de infração) e não buscava a multa.
- A checagem de citações verifica que o rótulo foi recuperado, não que a passagem sustenta a
  frase que ela encerra; isso exige ler as respostas.
- Disposições gerais de anexo, medidas com `nr12-rotary-plate-emergency-stop` (tipo
  `annex-general`, espera o Anexo X, item 1.3). A pergunta veio da comparação do usuário com
  o NotebookLM, que a respondeu a partir dos PDFs inteiros. Ela falha nas 10 configurações
  da busca, de propósito, e o agente cita o 1.3: o agente citou 0,97 em 39 perguntas
  (`gpt-6-luna`), com cerca de US$ 0,0004 e 3,3 s por pergunta, contra 0,0003 e 2,7 s.
- Uma rodada por pergunta: a saída do modelo varia, então uma pergunta pode trocar de
  resultado entre rodadas. A pergunta da escada citou certo em 1 de 3 rodadas antes de as
  alíneas serem validadas pelo pai.
- Cada chamada ao modelo tem cerca de 2.100 a 3.000 tokens de entrada e 90 a 130 de saída.
  Entre perguntas diferentes o cache cobre pouco: com cerca de uma chamada por pergunta, só
  o prompt de sistema e os schemas das ferramentas se repetem.
- As referências reversas são textuais: "art. 29 desta Consolidação" é achado, e também uma
  menção no contexto de outra lei. Itens de anexo são buscados só dentro do próprio anexo.
- A recusa nomeia as fontes indexadas (lidas de `sources`), então NR-10 e NR-11 entram no
  escopo quando forem carregadas.
