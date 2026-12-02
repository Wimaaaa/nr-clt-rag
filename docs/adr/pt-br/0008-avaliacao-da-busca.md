# ADR 0008: Avaliação da busca por refs esperadas, recall@5 e MRR@10

- **Status:** aceita
- **Data:** 2026-12-02

## Contexto

As fases 2 a 4 escolheram estratégias de chunking e de busca a partir de poucas verificações
manuais (ADR 0003, ADR 0007). Cada escolha deixou uma pergunta aberta que só um conjunto fixo
de perguntas resolve: chunk estrutural contra fixo, híbrido contra vetorial, a parte do ganho
que vem do atalho e a normalização do `ts_rank_cd`. A avaliação precisa ser barata o
bastante para rodar de novo a cada mudança e não pode depender de um LLM juiz.

## Decisão

- **Conjunto de perguntas:** `eval/questions.jsonl`, 30 perguntas sobre CLT e NR-12,
  rotuladas `paraphrase` (11), `vocabulary` (15) ou `reference` (4). As refs esperadas foram
  tiradas do texto extraído, cada uma no nível mais específico que responde
  (`art. 477, § 6º`, não `art. 477`). Várias refs esperadas são alternativas: qualquer uma
  responde.
- **Acerto:** um resultado acerta quando alguma de suas `metadata.refs` é igual a uma ref
  esperada. Só igualdade; filhos não contam (`12.16.3.1` não acerta `12.16.3`).
- **Métricas:** recall@5 (fração das perguntas com acerto nos 5 primeiros, o tamanho de um
  prompt de resposta) e MRR@10 (média de 1 / posição do primeiro acerto, 0 abaixo da 10ª).
  Também a média de tokens dos 5 primeiros, porque um chunk fixo lista cerca de 5 refs contra
  1 a 2 de um estrutural e tem mais chances de acertar.
- **Configurações:** {estrutural, fixo} x {vector, fulltext, hybrid-no-refs, vector+refs,
  hybrid}, para medir separadamente o efeito do RRF e o do atalho.
- **Sem filtro de norma:** o usuário não diz em qual norma buscar.
- **Verificação antes de rodar:** toda ref esperada precisa existir num chunk de cada
  estratégia, senão o runner para; uma pergunta impossível esconde um erro no gabarito.
- **Custo:** os embeddings das perguntas são calculados uma vez por rodada, numa chamada
  registrada no ledger (`embedding_eval`), e reaproveitados por todas as configurações.

## Alternativas consideradas

- **LLM juiz de relevância:** pega respostas fora das refs esperadas, mas custa a cada
  rodada, varia entre rodadas e avalia a busca com um modelo tão incerto quanto o que ela
  alimenta. Fica para a avaliação das respostas da fase 7, se for o caso.
- **Contar filhos de uma ref esperada como acerto:** facilita escrever respostas do tipo
  "12.6", mas um subitem sobre microempresas passaria a contar como resposta sobre todos os
  empregadores.
- **Recall sobre todas as refs esperadas:** as refs esperadas são alternativas, não um
  conjunto que precisa vir inteiro; exigir todas puniria uma resposta única correta.
- **Corrigir o gabarito quando uma pergunta falha em tudo** (`nr12-guards`): rejeitado; o
  gabarito diz o que responde à pergunta, não o que a busca devolve.

## Consequências

Resultados em 2026-12-02 (`eval/results.md`, normalização 0):

| estratégia | modo | recall@5 | MRR@10 | tokens top 5 |
|---|---|---|---|---|
| estrutural | vector | 0.80 | 0.72 | 863 |
| estrutural | fulltext | 0.40 | 0.32 | 1379 |
| estrutural | hybrid-no-refs | 0.73 | 0.57 | 1216 |
| estrutural | vector+refs | **0.90** | **0.84** | 862 |
| estrutural | hybrid | 0.87 | 0.70 | 1196 |
| fixo | vector | 0.80 | 0.64 | 1441 |
| fixo | vector+refs | 0.90 | 0.76 | 1428 |
| fixo | hybrid | 0.80 | 0.66 | 1447 |

- **Estrutural melhor que fixo** (ADR 0003 confirmada): mesmo recall, MRR maior, cerca de 40%
  menos tokens.
- **O atalho carrega o ganho do híbrido:** o recall de referências vai de 0.00–0.25 a 1.00.
- **O RRF com este full-text piora a posição:** um chunk em 1º só no vetor soma 1/61, menos
  que um em 5º no vetor e 3º no full-text (1/65 + 1/63). Com OR entre lexemas, palavras
  comuns ("máquina", "trabalho") casam boa parte do corpus, a lista do full-text é quase toda
  ruído e a "concordância" dela empurra o chunk certo para baixo. Contra vector+refs, o
  full-text ganhou 2 perguntas e perdeu 8.
- **Normalizar o `ts_rank_cd` não ajuda:** 1 e 4 mudam uma pergunta para cada lado; 2
  (dividir pelo tamanho) derruba o recall do híbrido estrutural para 0.73 ao favorecer chunks
  minúsculos. Fica 0. A flag 32 só muda a escala e não foi testada.
- **Não decidido aqui:** trocar o padrão de hybrid para vector+refs. O conjunto não tem
  perguntas com termos raros e exatos (códigos de normas, nomes específicos de máquinas),
  onde o full-text deveria ganhar; com 30 perguntas, uma pergunta vale 0.033. A decisão
  espera essas perguntas.
- Perguntas escritas pelo mesmo autor do sistema são um viés; as perguntas do usuário ainda
  serão acrescentadas.
