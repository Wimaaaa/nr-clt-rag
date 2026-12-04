# nr-clt-rag

> If you don't speak Portuguese, read the [English version](README.en.md).

Assistente que responde perguntas sobre a CLT e três Normas Regulamentadoras de segurança do
trabalho: NR-10 (eletricidade), NR-11 (movimentação de materiais) e NR-12 (máquinas). Cada
resposta cita o artigo ou item exato em que se apoia, e toda citação é conferida em código.

## O problema

Perguntas como "posso vender parte das férias?", "que proteções esta máquina precisa ter?" ou
"a que distância posso chegar de uma linha de 13,8 kV?" têm resposta exata, mas encontrá-la
dá trabalho:

- **As NRs são PDFs longos.** Só a NR-12 tem mais de 1000 itens em 12 anexos, com tabelas,
  glossários e itens revogados ainda impressos ao lado dos vigentes.
- **A CLT oficial guarda todas as redações antigas.** A página do Planalto mantém cada versão
  anterior de um artigo, riscada, ao lado do texto em vigor.
- **Um chatbot genérico inventa número de artigo ou cita texto revogado.** Nesse assunto,
  uma resposta plausível com a referência errada é pior do que nenhuma resposta.

## O que ele faz

- **Responde com citação**, no formato `[CLT, art. 143, § 1º]` ou
  `[NR-12, Anexo X, item 1.3]`.
- **Confere cada citação em código** contra os trechos realmente recuperados naquela
  resposta. Se nenhuma citação é válida, a resposta vira recusa.
- **Recusa quando o texto indexado não responde.** Não completa lacunas com a memória do
  modelo.
- **Indexa só o texto em vigor.** Redações revogadas e itens revogados ficam de fora já na
  extração.

Todas as fontes são públicas e oficiais (gov.br, planalto.gov.br). Projeto pessoal; não é
consultoria jurídica.

## Exemplos

> **Posso vender parte das minhas férias?**
>
> Sim. Você pode converter em abono pecuniário até **1/3 das férias** — em geral, 10 dias
> quando o direito é de 30 — recebendo por esses dias o valor da remuneração correspondente.
> [CLT, art. 143] O pedido deve ser feito até **15 dias antes do fim do período
> aquisitivo**. [CLT, art. 143, § 1º] Para férias coletivas, a conversão depende de acordo
> coletivo entre o empregador e o sindicato da categoria. [CLT, art. 143, § 2º]

Três citações até o nível de parágrafo, com uma única chamada ao modelo.

> **Quais as regras de segurança para uma máquina prato rotativo?**
>
> Para a **máquina prato rotativo (dublar)**, a NR-12 exige:
> - Proteções fixas nas laterais, na parte superior e na traseira [...]
>   [NR-12, Anexo X, item 10.1]
> - Dispositivo de restrição mecânica no prato rotativo; o espaço entre esse dispositivo e o
>   platô de prensagem deve ser de, no máximo, **4 mm**. [NR-12, Anexo X, item 10.1]
> - [...]
>
> O Anexo X também dispensa da parada de emergência as máquinas que não tenham esse
> dispositivo citado entre seus requisitos específicos. [NR-12, Anexo X, item 1.3]

A última frase vem das disposições gerais do anexo, que nenhuma busca por "prato rotativo"
encontra. O agente as junta na hora de responder ([O agente](#o-agente)).

> **Qual a distância da zona de risco numa instalação de 13,8 kV?**
>
> Para uma instalação de **13,8 kV**, a tensão está na faixa de **10 a menos de 15 kV**: o
> raio da **zona de risco é 0,38 m** a partir da parte energizada; o da zona controlada é
> 1,38 m. [NR-10, Anexo II]

A resposta está numa tabela que o PDF entrega uma célula por linha. A tabela é reconstruída
na extração, uma linha autoexplicativa por faixa de tensão ([Ingestão](#ingestão)).

## O que as medições mostraram

Cada decisão foi medida antes de ficar. Os achados que mais surpreenderam:

- **Dividir o texto pela estrutura da própria norma ganha de janelas de tamanho fixo**: nas
  181 perguntas do gabarito externo, recall@5 de 0,96 contra 0,85, com metade dos tokens
  por resposta.
- **A busca híbrida (vetor + full-text) perdeu para a busca só por vetor.** O ranking de
  full-text do Postgres não tem IDF: uma palavra rara pesa o mesmo que uma comum.
- **Maiúsculas atrapalham o embedding.** A mesma definição ficava em 13º lugar escrita "CESTO
  SUSPENSO" e em 1º escrita "Cesto suspenso".
- **A extração falha em silêncio.** Uma comparação de cada item extraído com o PDF original
  achou uma parte inteira de anexo engolida por um item anterior e definições que nunca
  tinham sido indexadas. Nada dava erro; o único sintoma seriam respostas piores.
- **O índice vetorial enganava a avaliação.** A avaliação media busca exata, enquanto o
  agente usava um índice aproximado que perdia a resposta certa em 5% das perguntas. Detalhes
  abaixo.

## Resultados

Dois gabaritos, 236 perguntas no total, mais 20 fora do escopo:

- **Externo: 181 perguntas e 15 fora do escopo.** Foram escritas pelo ChatGPT a partir dos
  PDFs e do HTML originais, sem ver o nosso texto extraído, e cobrem todos os anexos. É o
  teste principal, descrito mais abaixo.
- **Curado: 55 perguntas e 5 fora do escopo**, escritas durante o desenvolvimento, com as
  referências esperadas tiradas do texto extraído.
  - Por tipo: 19 paráfrases, 28 com o vocabulário da própria norma, 6 que citam uma
    referência, 1 cuja resposta não está no corpus e 1 que depende das disposições gerais de
    um anexo.
  - Por fonte: 23 da CLT, 16 da NR-12, 10 da NR-10 e 6 da NR-11.

Método na [ADR 0008](docs/adr/pt-br/0008-avaliacao-da-busca.md). Tabelas completas:

- busca: [`eval/external_retrieval.md`](eval/external_retrieval.md) e
  [`eval/results.md`](eval/results.md);
- agente: [`eval/external_results.md`](eval/external_results.md) e
  [`eval/agent_results.md`](eval/agent_results.md).

**Busca**, top 5 da busca padrão (vetor + atalho por referência exata), contra as
alternativas, nos dois gabaritos:

| chunking | busca | externo (181): recall@5 | MRR@10 | tokens no top 5 | curado (55): recall@5 | MRR@10 | tokens no top 5 |
|---|---|---|---|---|---|---|---|
| **estrutural** | **vetor + atalho por referência** | **0,96** | **0,87** | **644** | **0,91** | **0,83** | **764** |
| estrutural | híbrida (vetor + full-text, RRF) | 0,88 | 0,68 | 960 | 0,89 | 0,72 | 1040 |
| estrutural | só vetor | 0,95 | 0,86 | 645 | 0,82 | 0,73 | 752 |
| estrutural | só full-text | 0,45 | 0,30 | 1311 | 0,44 | 0,33 | 1341 |
| fixo, 1000 caracteres | vetor + atalho por referência | 0,85 | 0,72 | 1424 | 0,91 | 0,74 | 1437 |

**Agente** (`gpt-6-luna`, esforço de raciocínio baixo), nas 55 perguntas do gabarito curado.
O resultado no gabarito externo está mais abaixo.

| recuperou | citou | citações inválidas | fora do escopo recusadas | chamadas ao modelo / pergunta | USD / pergunta | s / pergunta |
|---|---|---|---|---|---|---|
| 0,98 | 0,98 | 1 | 5 / 5 | 1,1 | 0,0004 | 2,9 |

*Recuperou*: um dispositivo esperado estava entre os trechos que o agente leu. *Citou*: um
dispositivo esperado está entre as citações válidas da resposta. A recusa fora do escopo é
reconhecida pelo texto fixo de recusa, então uma recusa com outras palavras não conta.

O que esses números dizem e o que não dizem:

- O chunk estrutural ganha da janela fixa com cerca de metade dos tokens por resposta. No
  gabarito externo ganha também em recall (0,96 contra 0,85); no curado empata em recall e
  ganha em posição (MRR 0,83 contra 0,74).
- O atalho por referência quase não pesa no gabarito externo (0,96 contra 0,95 só com
  vetor), que tem poucas perguntas citando artigo ou item. No curado ele vale 0,09 de
  recall.
- A busca híbrida perdeu para a vetorial. O `ts_rank_cd` do Postgres não tem IDF: em
  "regras de descanso durante a datilografia", "datilografia" (4 chunks) pesa o mesmo que
  "durante" (88). O RRF premia os chunks em que as duas listas concordam, o que empurrou
  respostas certas para baixo
  ([ADR 0009](docs/adr/pt-br/0009-busca-padrao-vetor-e-atalho.md)). BM25 não está
  disponível no plano gratuito do Supabase.
- No gabarito curado, uma pergunta move o recall em 0,018; no externo, em 0,006. Os números
  do agente são de uma execução por pergunta, e a saída do modelo varia entre execuções.
- As 16 perguntas da NR-10 e da NR-11 foram escritas depois de ler o texto extraído, e todas
  acertaram no top 5. Perguntas de quem não leu o texto são mais difíceis: várias das 9
  perguntas do autor sobre CLT e NR-12 revelaram erros reais. É para isso que existe o
  gabarito externo abaixo.

**Gabarito externo, de ponta a ponta.** 181 perguntas mais 15 fora do escopo, escritas pelo
ChatGPT a partir dos PDFs e do HTML originais ([prompt](eval/external/PROMPT.md)). Cada pergunta traz um
trecho literal da fonte. Antes de qualquer execução, cada trecho é procurado nos itens
extraídos: os 181 foram encontrados no dispositivo que o ChatGPT indicou, sem texto perdido
na extração. Um modelo avaliador compara a resposta do agente com a resposta do gabarito
([`eval/external_results.md`](eval/external_results.md)):

| recall@5 | recuperou | citou | corretas | parciais | erradas | recusou | fora do escopo recusadas |
|---|---|---|---|---|---|---|---|
| 0,96 | 0,99 | 0,98 | 171 | 8 | 0 | 2 | 12 / 15 |

As respostas parciais deixam de fora uma condição ou exceção do dispositivo. Duas das três
perguntas fora do escopo não reconhecidas como recusa são recusas com outras palavras.

**O índice vetorial enganava a avaliação**
([ADR 0013](docs/adr/pt-br/0013-busca-vetorial-exata.md)). A primeira execução do gabarito
externo teve 5 respostas erradas. Quatro eram perguntas da NR-11 cujo chunk esperado a
avaliação da busca punha em 1º lugar.

- Depois das cargas da NR-10, da NR-11 e da CLT, o planejador do Postgres passou a usar o
  índice HNSW, que é aproximado.
- O agente, com uma ou duas buscas por conexão, recebia o índice.
- A avaliação, com centenas de buscas na mesma conexão, recebia comandos preparados. O plano
  genérico deles não consegue usar um índice parcial e varre todas as linhas: busca exata.

O índice tirava o chunk esperado do top 10 em 11 de 236 perguntas, e ainda em 4 depois de um
`REINDEX`. O índice saiu: uma varredura exata de cerca de 2200 vetores leva 15 ms, e a
avaliação agora mede o que o agente recebe. As respostas erradas foram de 5 para 0.

Depois, uma varredura de parâmetros mediu quanto custa ajustar o índice em vez de removê-lo
([`eval/hnsw_bench.md`](eval/hnsw_bench.md)): com os padrões do pgvector, um índice novo
perde 15 das 236 perguntas. Com `m = 32` e `ef_search = 200`, não perde nenhuma e responde
em 1,8 ms, contra 13 ms da busca exata. Neste tamanho a diferença não compensa a
complexidade; com um corpus muito maior, essa é a configuração de partida, medida da mesma
forma.

## Como funciona

### Ingestão

```mermaid
flowchart LR
    A[PDFs do gov.br<br/>HTML do planalto.gov.br] -->|download, sha256| B[data/raw]
    B -->|extract_nr<br/>PyMuPDF| C[itens por NR<br/>número, texto, hierarquia]
    B -->|extract_clt<br/>BeautifulSoup| D[artigos e dispositivos<br/>texto riscado removido]
    C --> E[chunk<br/>estrutural + fixo]
    D --> E
    E -->|text-embedding-3-small<br/>pelo ledger de uso| F[(Postgres + pgvector<br/>chunks, sources, model_usage)]
```

- **Só o texto em vigor é indexado**
  ([ADR 0004](docs/adr/pt-br/0004-fontes-oficiais-e-texto-vigente.md)). A CLT do Planalto
  guarda todas as redações anteriores de um artigo, riscadas com `<strike>` ou CSS.
  Indexá-las deixaria o modelo citar uma regra revogada com uma citação de aparência válida.
  O extrator as descarta, junto com os artigos revogados por inteiro e as marcas de medidas
  provisórias que perderam a vigência.
- **Um extrator para três PDFs de NR**
  ([ADR 0011](docs/adr/pt-br/0011-extracao-de-nr-em-varios-pdfs.md)).
  - **O problema:** os PDFs dispõem o mesmo tipo de texto de jeitos diferentes. Listas dentro
    de itens recomeçam em 1, itens revogados continuam impressos, o glossário fica no corpo,
    uma tabela sai uma célula por linha e números de página caem no meio de frases.
  - **As regras:** um número só conta como item se puder seguir o anterior, itens revogados
    são descartados, e a tabela é reconstruída com uma linha autoexplicativa por faixa de
    tensão.
  - **A verificação:** a cada mudança, a NR-12 é extraída de novo e comparada com a versão
    anterior. Isso pegou várias regras que consertavam um PDF e quebravam outro, e três
    definições da NR-12 que o primeiro extrator descartava sem deixar rastro.
- **Auditoria da extração**
  ([ADR 0012](docs/adr/pt-br/0012-auditoria-de-extracao-e-tabelas.md)).
  `scripts/audit_extraction.py` confere cada item extraído contra a fonte bruta, sem modelo:
  - cobertura por 5-gramas de palavras (texto perdido ou inserido);
  - buracos na numeração;
  - frases cortadas;
  - tabelas achatadas;
  - subtítulos tratados como item.

  O ruído conhecido (cabeçalhos, texto revogado, marcadores de anexo) é classificado e
  contado, não listado. A primeira execução achou:
  - a parte B do Anexo I da NR-12, uma segunda lista numerada a partir de 1, engolida pelo
    item 1.4;
  - dois quadros achatados em sequências ilegíveis de números;
  - os campos de um formulário indexados como itens 9 a 16 do Anexo XII;
  - dois dispositivos da CLT que dizem só "Revogado." indexados como norma.

  Os quadros agora são lidos das células de tabela do PDF, uma linha autoexplicativa por
  linha. `tests/test_extraction_nr.py` guarda um retrato de cada fonte e os casos corrigidos.
- **Chunking estrutural** ([ADR 0003](docs/adr/pt-br/0003-chunking-estrutural.md)): um chunk
  por item de NR ou artigo da CLT, para que cada chunk corresponda a uma referência citável.
  - Itens curtos se juntam ao item pai. Os longos se dividem por alínea ou parágrafo,
    repetindo o caput em cada parte.
  - O texto que vai para o embedding leva o caminho na hierarquia ("NR-12 > Anexo X -
    Máquinas para fabricação de calçados e afins > Máquina prato rotativo (dublar)"), que diz
    ao vetor do que trata um item como "10.1".
  - Títulos em maiúsculas passam antes para caixa de frase: "o que é um cesto suspenso?" deu
    0,531 contra "CESTO SUSPENSO: ..." e 0,598 contra "Cesto suspenso: ...", 13º lugar contra
    1º.
  - Uma versão de tamanho fixo (1000 caracteres, sobreposição de 120) é carregada ao lado
    para comparação.
- **Toda chamada paga a modelo passa por um ledger**, com preços registrados e teto de gasto
  ([ADR 0006](docs/adr/pt-br/0006-ledger-de-uso-e-teto-de-gasto.md)). Carregar a CLT
  inteira custa cerca de USD 0,007; o projeto inteiro gastou menos de USD 1.

### Busca

`src/retrieval/hybrid_search.py`, modo padrão `vector`:

1. **Atalho por referência exata.** Referências citadas na pergunta ("art. 59, § 2º", "item
   12.6", "Anexo VIII, item 2.7") são lidas por regex, e os chunks correspondentes vão para
   o topo. Embeddings distinguem mal "art. 59" de "art. 58". O atalho leva o recall das
   perguntas por referência de 0,25 para 1,00.
2. **Busca vetorial** sobre os chunks estruturais: distância de cosseno, varredura exata, sem
   índice vetorial ([ADR 0013](docs/adr/pt-br/0013-busca-vetorial-exata.md)).
3. Full-text (configuração `pt_unaccent`, stopwords removidas antes do `unaccent`) e fusão
   RRF (k = 60) continuam disponíveis em `--mode hybrid|fulltext`, para comparação.

### O agente

```mermaid
flowchart LR
    S((início)) --> R[busca<br/>pergunta literal, k = 10]
    R --> M[modelo<br/>gpt-6-luna]
    M -->|chamadas de ferramenta| T[ferramentas<br/>SearchPassages, GetItem]
    T --> M
    M -->|resposta| F[finish<br/>confere citações]
    F --> E((fim))
```

O agente é um grafo LangGraph explícito em `src/agent/graph.py`
([ADR 0010](docs/adr/pt-br/0010-agente-busca-primeiro-citacoes-verificadas.md)).

- **Busca primeiro.** A pergunta literal é buscada antes de o modelo agir. Quando o modelo
  escrevia a primeira busca, perdiam-se respostas que a reescrita dele deixava de fora, e
  custava uma chamada a mais.
- **Duas ferramentas.**
  - `SearchPassages` faz as buscas seguintes do próprio modelo.
  - `GetItem` traz um dispositivo pela referência.

  Cada trecho traz uma linha **"Citado por"**, com os dispositivos cujo texto o menciona,
  achados por regex na hora da consulta. É assim que o agente vai do art. 29 (o dever de
  anotar a data de admissão) ao art. 29-A (a multa), uma pergunta de dois saltos que nenhum
  chunk sozinho responde.
- **Disposições gerais dos anexos.** Trechos de um anexo da NR-12 com várias seções trazem
  junto, na hora da resposta, a seção geral daquele anexo.
  - Pôr a seção geral no embedding de cada chunk faria as máquinas do anexo parecerem iguais
    para a busca.
  - Juntá-la depois da busca custa tokens, mas não mexe na posição dos resultados.

  É daí que vem a dispensa da parada de emergência no exemplo acima.
- **Citações conferidas.** Cada citação usa um rótulo por colchete (`[CLT, art. 59, § 2º]`).
  O nó `finish` confere cada uma contra os rótulos que as ferramentas mostraram nessa
  execução. Uma alínea ou um inciso vale pelo dispositivo pai. Uma resposta sem nenhuma
  citação válida é trocada pela recusa.
- **No máximo 6 chamadas ao modelo.** A última vai sem ferramentas, então o ciclo sempre
  termina com uma resposta.

## Limitações

- **A verificação prova que o rótulo foi recuperado, não que o trecho sustenta a frase.**
  Uma citação certa com uma afirmação errada passa. Perguntado sobre a regra da OSHA para
  bloqueio de máquinas nos Estados Unidos, o agente respondeu 29 CFR 1910.147 de memória e
  avisou que isso estava fora das fontes. Também citou o item 12.11.3 da NR-12 para a regra
  brasileira: uma citação válida, então a verificação deixou passar.
- **Valores definidos fora do corpus não são respondidos.** "Qual é o salário mínimo atual?":
  a CLT define o salário mínimo (art. 76), mas o valor é fixado todo ano por lei federal. O
  agente diz isso e cita o art. 76: correto, mas pouco útil.
- **Dispositivos superados sem revogação expressa são indexados como estão escritos.**
  - O art. 120 ainda fixa a multa por pagar abaixo do mínimo em "cinquenta e dois mil
    cruzeiros".
  - O capítulo ainda fala em salários mínimos regionais, que a Constituição de 1988
    unificou.

  O agente cita o art. 120 com uma nota sobre a moeda; nada no índice sinaliza esses
  dispositivos.
- **Artigos revogados não são indexados**, então "o art. X foi revogado?" não tem resposta.
  Uma definição pode sobreviver à regra: o item 10.14.1 da NR-10 (direito de recusa) foi
  revogado em 2019, e a regra hoje está na NR-01, que não é indexada. O glossário da NR-10
  ainda define "Direito de Recusa", e o agente responde a partir dessa definição.
- **Regras parecidas em normas diferentes competem.** Em "Operador de empilhadeira precisa
  de cartão de identificação?", o item 12.16.10 da NR-12 (máquinas autopropelidas) fica
  acima do 11.1.6 da NR-11 (equipamentos de transporte motorizados). Os dois são
  recuperados, e a resposta precisa distinguir um do outro.
- **O extrator de NR tem uma exceção nomeada para cada anexo fora do padrão** (a tabela e os
  currículos de treinamento da NR-10). Uma NR nova precisa da mesma inspeção.
- **Há erros reais de busca.** "Proteção nas partes que podem machucar" (esperado: item
  12.5.1 da NR-12) falha em todas as configurações: a busca vetorial traz itens que já
  pressupõem a proteção. Perguntas de dois saltos dependem de o modelo seguir o "Citado
  por".
- Referências abaixo do nível de parágrafo ("art. 482, alínea f") caem no artigo.
- Tabelas da CLT só entram quando continuam uma frase; as tabelas de atividades anexas depois
  do art. 922 não são indexadas.
- Não é consultoria jurídica. O corpus é um retrato de uma data (hashes e datas em
  `data/sources.json`).

## Comparação com o NotebookLM

Os mesmos PDFs das NRs e a CLT do Planalto foram carregados no NotebookLM, que lê os
documentos inteiros em vez de trechos recuperados:

- **"Regras de segurança para uma máquina prato rotativo":** o NotebookLM trouxe a dispensa
  da parada de emergência do Anexo X, que este agente perdia na época. A etapa das
  disposições gerais dos anexos foi criada por causa disso, com uma pergunta de avaliação
  que a mede.
- **"Multa por pagar abaixo do mínimo":** o NotebookLM citou o trecho certo, o art. 120 em
  vigor ("cinquenta e dois mil cruzeiros"). Mas escreveu "50 a 2.000 cruzeiros": leu
  "cinquenta e dois mil" como "cinquenta a dois mil". A visualização da fonte também mantém
  as quatro versões do art. 120, as riscadas marcadas. Citação certa com afirmação errada: o
  mesmo limite que a verificação de citações deste projeto tem.

O contexto longo enxerga remissões que a busca perde. Não torna a leitura mais confiável, e
mantém as redações revogadas ao lado do texto em vigor.

## Como rodar

Requer Python 3.12, um Postgres com pgvector (um projeto gratuito do Supabase, ou o
`docker-compose.yml` deste repositório) e uma chave da API da OpenAI.

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # bin/ no Linux/macOS
cp .env.example .env                       # DATABASE_URL, OPENAI_API_KEY, BUDGET_USD
python -m scripts.apply_schema
python -m src.ingest.download
python -m src.ingest.extract_nr NR-10 NR-11 NR-12
python -m src.ingest.extract_clt
python -m scripts.audit_extraction         # itens extraídos contra a fonte bruta
python -m tests.test_extraction_nr         # retratos e erros de extração conhecidos
python -m src.ingest.chunk NR-10 NR-11 NR-12 CLT
python -m src.index.load NR-10             # depois NR-11, NR-12, CLT
python -m src.agent.graph                  # interativo; ou passe uma pergunta, --trace
python -m src.eval.run                     # avaliação da busca
python -m src.eval.agent_run               # avaliação do agente
python -m src.eval.external run            # gabarito externo, com modelo avaliador
```

Uma resposta pela linha de comando:

```text
$ python -m src.agent.graph "posso vender parte das minhas férias?"
Sim. Você pode converter em abono pecuniário até **1/3 das férias** [...] [CLT, art. 143]
[...]
[1 model calls | valid citations: 3 | refused: False | USD 0.00046]
```

No Windows, defina `PYTHONIOENCODING=utf-8` para ver os acentos no console. Todos os
comandos estão em [`AGENTS.md`](AGENTS.md).

## Repositório

| Caminho | Conteúdo |
|---|---|
| `src/ingest/` | download, extração (PDFs das NRs, HTML da CLT), chunking |
| `src/index/` | embeddings e carga |
| `src/retrieval/` | busca vetorial, full-text e híbrida; atalho por referência |
| `src/agent/` | grafo LangGraph, ferramentas, verificação de citações |
| `src/eval/` | avaliação da busca, do agente e do gabarito externo |
| `src/ledger.py` | preços dos modelos, teto de gasto, registro de uso |
| `scripts/` | schema, migrações, auditoria da extração, relatório de uso |
| `sql/` | schema e migrações numeradas |
| `eval/` | perguntas, gabaritos, resultados salvos |
| `docs/adr/` | decisões de arquitetura, em [português](docs/adr/pt-br/README.md) e inglês |
| `docs/plan.md` | estado e próximos passos (em inglês) |

Stack: Python, PostgreSQL 17 + pgvector, embeddings e modelos de chat da OpenAI, LangGraph.

## Licença

Código sob a [licença MIT](LICENSE). O repositório não redistribui o texto das normas: o download parte das fontes oficiais listadas em `data/sources.json`. Textos de lei e atos oficiais não são protegidos por direito autoral (Lei 9.610/98, art. 8º, IV). Este projeto não é assessoria jurídica.
