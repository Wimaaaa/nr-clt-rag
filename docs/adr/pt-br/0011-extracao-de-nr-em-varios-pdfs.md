# ADR 0011: Um extrator de NR para três PDFs: numeração verificada em sequência, formas de anexo, caixa de frase

- **Status:** aceita; a alternativa de tabelas revista pela 0012
- **Data:** 2026-12-03

## Contexto

`extract_nr.py` foi escrito sobre o PDF da NR-12. A fase 6 o roda na NR-10 (2019) e na NR-11
(2016), que dispõem o mesmo tipo de texto de outro jeito. Rodado como estava, teria produzido
itens errados sem erro algum (AGENTS.md: erros de extração não levantam exceção, produzem
respostas piores):

- A NR-10 tem números de página soltos e não tem o cabeçalho "Este texto não substitui...";
  "22. Risco: ... das" / "13" / "pessoas." viraria o item 13 do glossário.
- Uma lista numerada dentro de um item recomeça em 1 (NR-11 Anexo I, 5.7, "Módulo I ... 9.
  Metodologias de Análise de Riscos"). Com `key > last`, "9." depois de 5.7 vira o item 9, e
  o item 6 verdadeiro deixa de avançar.
- Itens revogados com o texto ainda impresso ("10.14.5 ... (Revogado pela Portaria SEPRT
  n.º 915/2019)"); a NR-12 imprime só o número.
- Um glossário no corpo, sob "GLOSSÁRIO", numerado "1. Alta Tensão (AT): ..." (NR-10).
- Anexos que não são listas de itens: uma tabela de raios por tensão, uma célula por linha
  do PDF (NR-10 Anexo II), e dois currículos de treinamento cujas listas de tópicos recomeçam
  em 1 (NR-10 Anexo III).
- Marcador "ANEXO II" sozinho, bloco de publicação entre o marcador e o título (NR-11),
  "10.2 - MEDIDAS DE CONTROLE", subtítulos de 3º nível, títulos com mais de 110 caracteres,
  "Acrescentado pela Portaria", um termo de glossário justificado com uma palavra por linha.

## Decisão

Um extrator com regras gerais, mais uma exceção nomeada por leiaute que não é lista de itens:

- **Um número só inicia item se puder suceder o anterior** (`_follows`): seu primeiro filho,
  ou o próximo irmão dele ou de um ancestral, com salto de no máximo 3. Substitui
  `key > last`.
- **Títulos e subtítulos exigem o primeiro filho em seguida.** Uma linha longa de primeiro
  nível (110 a 130 caracteres) ou uma linha curta mais profunda sem ponto final só é título
  quando o parágrafo seguinte é o filho `.1`.
- **Itens revogados são descartados** quando a primeira linha traz "(Revogado"; uma alínea
  revogada perde só a sua linha (ADR 0004).
- **Formas de anexo:** o texto antes do primeiro item de um anexo é um item cujo ref é o
  próprio anexo (`Anexo II`); definições em maiúsculas nesse trecho viram um item por termo
  (`Anexo XII:Cesto suspenso`); um glossário no corpo é o bloco `Glossário`
  (`Glossário:<termo>`, citado `[NR-10, Glossário, <termo>]`); `WHOLE_SECTIONS` mantém o
  Anexo III da NR-10 como um item por curso.
- **A tabela de raios da NR-10 é reconstruída** com uma linha por faixa de tensão que diz o
  que contém ("Faixa de tensão ≥10 e <15 kV: raio da zona de risco Rr = 0,38 m; raio da zona
  controlada Rc = 1,38 m"), para que qualquer parte cortada pelo chunker se leia sozinha.
- **Títulos e termos inteiramente em maiúsculas vão para caixa de frase**, mantendo "(AT)",
  "NR-11" e numerais romanos. O texto dos itens fica como impresso.
- **Verificação de regressão:** depois de cada mudança, a NR-12 é reextraída e comparada
  com a saída anterior.

## Alternativas consideradas

- **Um extrator por NR:** nenhuma regra compartilhada para quebrar, mas três cópias do mesmo
  parsing e de cada correção; a maioria das regras daqui (sequência, quebra de página, texto
  revogado) vale para todas.
- **Manter `key > last` e filtrar entradas de lista pela forma** (curtas, terminando em
  ";"): entradas de lista e itens se parecem ("6. Disposições gerais" contra "6. Acidentes
  com movimentação ..."); a numeração é o sinal confiável.
- **Só um limite de comprimento para títulos:** subir de 110 para 130 transformou três
  requisitos da NR-12 (115 a 129 caracteres, como o Anexo III 4 "As plataformas móveis devem
  ser estáveis, ...") em títulos, e cada um virou a seção de todos os itens seguintes do
  anexo.
- **Extrair tabelas de forma genérica** (PyMuPDF `find_tables`, posição das colunas): uma
  tabela do corpus precisa disso; o custo de um parser geral e de verificá-lo é maior que uma
  função fácil de ler. (Revista na ADR 0012: os quadros da NR-12, achados pela auditoria,
  são lidos das células do `find_tables`; a tabela da NR-10 continua com `_table_rows`.)
- **Manter a caixa impressa:** "o que é um cesto suspenso?" contra a mesma definição teve
  cosseno 0,531 com "CESTO SUSPENSO:" e 0,598 com "Cesto suspenso:"
  (`text-embedding-3-small`); a definição foi do 13º lugar para o 1º. Os títulos de seção
  estão no caminho embutido de cada chunk, então a caixa alta afetava todos os vetores da
  NR-10.

## Consequências

- NR-10: 130 itens (96 no corpo, 31 no glossário, Anexo II, Anexo III como 2 cursos), 3
  itens revogados descartados (10.13.1, 10.14.1, 10.14.5); 125 chunks estruturais e 43 fixos.
  NR-11: 127 itens (32 no corpo, 95 no Anexo I com o glossário de 28 termos), 11.2.6
  descartado; 113 chunks estruturais e 34 fixos.
- Mudanças na NR-12, todas conferidas no diff: o QUADRO I do Anexo I ganha os sinais ≤; um
  número de página "165" sai do item 16 do Anexo XII; 28 itens cortados por quebra de página
  são reunidos; legendas de figura ganham uma entrada por linha; os títulos de seção do
  Anexo XII perdem a caixa alta; e três definições que eram descartadas em silêncio (cesta
  aérea, cesto acoplado, cesto suspenso, antes do item 1 do Anexo XII) passam a ser
  indexadas. 1054 itens, 1024 chunks estruturais.
- O item 10.14.1 da NR-10 (direito de recusa) está revogado, mas o glossário da NR-10 ainda
  define "Direito de Recusa"; a regra vigente está na NR-01, não indexada. O agente responde
  a partir da definição.
- Avaliação (`eval/results.md`, 55 perguntas, 16 novas sobre NR-10/NR-11, escritas depois de
  ler o texto extraído): busca padrão com recall@5 0,91 e MRR@10 0,83; as 39 perguntas
  anteriores ficam em 0,87 / 0,82. As 16 novas acertam no top 5.
- `WHOLE_SECTIONS` e `_table_rows` são exceções nomeadas para um anexo cada; uma NR nova com
  outros leiautes precisa da sua própria inspeção, como esta precisou.
