# ADR 0003: Chunking estrutural por item e artigo, com baseline de tamanho fixo

- **Status:** aceita
- **Data:** 2026-12-02

## Contexto

As respostas precisam citar a unidade da norma: `[NR-12, item 12.6.1]`, `[CLT, art. 59, § 2º]`.
Nas NRs a unidade é o item numerado (`12.6.1`, `Anexo VIII:1.1`); na CLT, o artigo com caput,
parágrafos, incisos e alíneas. Medido na NR-12 (1014 itens, tokenizador `cl100k_base`):
mediana de 62 tokens, p10 de 32, p99 de 475, máximo de 1991.

## Decisão

Extração e chunking são etapas separadas: a extração gera um registro por item ou artigo em
`data/interim/`; o chunking decide como juntar e dividir (`src/ingest/chunk.py`).

**Estratégia estrutural:**
- Um chunk por item (NR) ou artigo (CLT).
- Item com menos de **30 tokens** se junta ao item pai; se o pai é um título de seção, ao chunk
  anterior da mesma seção. A junção não passa de **400 tokens**.
- Item com mais de 400 tokens se divide por alínea ou definição em partes de até 300 tokens,
  **repetindo o texto do caput** em cada parte. Na CLT, artigo longo se divide por parágrafo.
- **CLT** (`structural_clt`), medida em 841 artigos: mediana de 104 tokens, p90 364, máximo
  1413. Um chunk por artigo até 400 tokens (92% deles). Artigos curtos **não** são juntados:
  até o menor é uma frase completa, e juntar dois artigos quebra a `ref` do chunk. Artigo
  maior se divide em partes de até 300 tokens por parágrafo; toda parte sem o caput repete a
  **primeira linha** do caput (o caput inteiro não cabe quando é ele o longo: o art. 611-B tem
  caput de 865 tokens com 30 incisos, cortado por inciso, cada pedaço repetindo "Constituem
  objeto ilícito ... dos seguintes direitos: [...]"). O caminho é título > capítulo > seção >
  epígrafe. As anotações ("Redação dada pela Lei nº ...") ficam fora do `indexed_text`, em
  `metadata.amendments`: repetidas em centenas de artigos, puxariam o vetor e a busca textual
  para as leis que alteraram.
- Duas colunas de texto: `content` (o texto citável, com o número do item) e `indexed_text`
  (caminho hierárquico + conteúdo), que é o que vira embedding e `tsvector`.
- `metadata.refs` lista todos os itens cobertos pelo chunk. Na CLT: o artigo e cada
  dispositivo do chunk (`["art. 59", "art. 59, § 1º", ...]`), nas duas estratégias, para que
  um gabarito no nível do artigo ou do parágrafo funcione do mesmo jeito.

**Baseline de tamanho fixo:** janelas de 1000 caracteres com 120 de sobreposição, cortadas no
espaço, sobre o **mesmo texto limpo** (com títulos de seção), sem prefixo hierárquico.
`metadata.refs` lista os itens que a janela toca.

## Alternativas consideradas

- **Só tamanho fixo:** mistura vários requisitos num vetor e corta itens no meio; a citação
  vira "algum lugar entre 12.5.17 e 12.6.2".
- **Chunking semântico (corte por mudança de similaridade entre frases):** ignora a estrutura
  que a norma já fornece e custa embeddings extras.
- **Um chunk por item sem juntar os curtos:** itens como "d) servoacionadas;" geram vetores
  sem significado.

## Consequências

- As duas estratégias convivem na tabela `chunks` (coluna `strategy`) e são avaliadas com o
  mesmo gabarito via `metadata.refs`. O baseline é favorecido: um chunk que toca o item conta
  como acerto mesmo cortando-o.
- O baseline difere em duas variáveis (fronteira do corte e prefixo hierárquico). Separar o
  efeito de cada uma exige uma ablação, ainda não feita.
- NR-12: 997 chunks estruturais (mediana de 105 tokens) e 395 fixos (cerca de 280 tokens).
- CLT: 957 chunks estruturais (mediana de 188 tokens com o caminho, máximo 501; 68 artigos
  divididos) e 559 fixos (cerca de 285 tokens).

## Evidência

Busca vetorial em 2026-12-02, pergunta "O que a NR-12 diz sobre dispositivos de parada de
emergência?": estrutural devolveu 12.6.1.1, 12.6.1, 12.6.2, 12.6.3 e 12.6.5 (similaridade
cerca de 0,80); fixo devolveu janelas que misturam 3 a 6 itens (cerca de 0,73), a primeira
começando no meio de uma frase.

CLT, mesmo dia. "Qual o limite de horas extras por dia?": estrutural pôs o art. 59 em
primeiro (0,70); fixo o pôs em terceiro, numa janela que começa no meio da frase e toca 7
refs. "O empregado pode vender parte das férias?": estrutural pôs o art. 143 em primeiro
("converter 1/3 ... em abono pecuniário", sem nenhuma palavra em comum com "vender"); fixo o
pôs em segundo.
