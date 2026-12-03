# ADR 0012: Auditoria da extração por 5-gramas de palavras, quadros pelas células da tabela, checagem das citações externas

- **Status:** aceita; substitui em parte a alternativa "interpretar tabelas de forma genérica" da 0011
- **Data:** 2026-12-03

## Contexto

Erros de extração não levantam exceção; produzem respostas piores (AGENTS.md). A fase 6
achou, lendo a saída à mão, três definições da NR-12 descartadas em silêncio (Anexo XII cesta
aérea, cesto acoplado, cesto suspenso). A fase 9 pede uma checagem que ache esse tipo de
perda nas quatro fontes sem uma pessoa ler 2.100 itens, e um jeito de usar um gabarito
escrito por outro modelo (ChatGPT, a partir dos mesmos PDFs) sem confiar nas citações dele.

A primeira auditoria mostrou o que a revisão manual não tinha visto:

- O Anexo I da NR-12 tem duas partes com letra, "A) ..." e "B) ...", cada uma recomeçando
  em 1. A parte B (itens B.1 a B.2.2) tinha sido engolida pelo item 1.4.
- Os quadros da NR-12 (Anexo I, distância C; Anexo XI, Quadros I e II) saíam achatados: uma
  célula por linha, marcas "X" sem coluna, uma linha partida por quebra de página. Os quadros
  do Anexo XI faziam parte do item 17 (a placa de informações) e eram citados assim.
- O formulário de verificação do Anexo XII gerava os itens 9, 13, 14 e 16 a partir dos
  números dos campos.
- Subtítulos curtos terminados em ponto (Anexo IX "1.2.6 Do sistema de proteção.") viravam
  itens, e a seção de um subtítulo vazava para o irmão seguinte.
- Uma página que começa com um número citado ("12.38 ...") era lida como item novo (Anexo
  VIII 2.6.4 cortado em dois).
- CLT: dispositivos que dizem só "Revogado." (art. 432 § 2º, art. 433 parágrafo único) eram
  indexados; uma vírgula solta depois de uma anotação (art. 525).

## Decisão

**Auditoria (`scripts/audit_extraction.py`, sem modelo, sem banco).**

- O texto bruto é lido sem passar pelos extratores (`src/ingest/source_text.py`: linhas do
  PDF sem cabeçalho e números de página; blocos do HTML da CLT sem texto riscado),
  normalizado (caixa, acentos, aspas, travessões, hifens de fim de linha, números de item) e
  cortado em 5-gramas de palavras. Uma palavra da fonte está *coberta* se algum 5-grama que a
  contém aparece em algum item; uma palavra de item é *inserida* se nenhum 5-grama que a
  contém aparece na fonte.
- As palavras perdidas são classificadas como ruído conhecido antes de ir para o relatório:
  folha de rosto, marcadores de anexo e blocos de publicação, trechos revogados (da primeira
  linha do item até a nota "(Revogado"), rótulos de figura, frases de abertura de
  definições, tabelas reconstruídas e, na CLT, texto revogado, vetado ou caduco. O que sobra
  é suspeito.
- Numeração (lacunas, duplicatas, números no início de linha dentro de um item), forma
  (frases cortadas, início em minúscula, caixa alta que não está na fonte, glifos de uso
  privado, tabelas achatadas, itens de uma linha sem verbo com filhos) e um mapa dos anexos
  completam o relatório. Achados de forma que batem com a fonte como impressa são contados,
  não listados.
- `tests/test_extraction_nr.py` guarda um snapshot por fonte (ref, hash do texto, hash da
  seção) e os casos fixos de cada bug achado, e falha se o hash de um arquivo bruto diferir
  de `data/sources.json`.

**Quadros pelas células da tabela.** Abaixo de um título "QUADRO <romano> -" (e na página
seguinte a uma página que terminou dentro de uma tabela) o extrator lê as células do
`find_tables` do PyMuPDF e escreve uma linha autoexplicativa por linha da tabela ("Quadro I
...: Máquina: Pulverizadores; marcado com X em: ..."). Uma linha cortada por quebra de
página é unida à anterior; uma célula com vários valores vira várias linhas. Um quadro que o
item anterior não menciona ("conforme Quadro I") é um item próprio, `Anexo XI:Quadro I`.

**Partes com letra e formulários.** Um título de parte "A) ..." recomeça a numeração e
prefixa as refs: `Anexo I:A.1.3`, citado "Anexo I, item A.1.3". Um formulário ("Lista de
verificação") é um item só até o fim do anexo.

**Checagem das citações externas (`src/eval/external.py check`).** Cada citação é casada em
ordem (difflib sobre as palavras) com itens isolados e com pares de itens consecutivos; pelo
menos 85% das palavras em ordem conta como encontrada. "found" quer dizer no item que a
localização indica (ou abaixo dele); "found-elsewhere", em outro item; num empate, vence o
item da localização. Uma citação copiada no leiaute de tabela do PDF (sequências de
espaços) é casada com as palavras em qualquer ordem, já que o extrator reescreveu as linhas.
Uma citação que não está em item nenhum é procurada no texto bruto: se está no texto
vigente, é perda de extração (bug nosso); se só em texto revogado ou riscado, a pergunta é
ruim; se em lugar nenhum, a pergunta é ruim (inventada). Só as perguntas aprovadas entram em
`eval/external_questions.jsonl`, separado do gabarito curado.

## Alternativas consideradas

- **Alinhamento de sequência do documento inteiro** (difflib entre o texto bruto e os itens
  concatenados): exato quanto à ordem, mas uma tabela reordenada ou um quadro movido desloca
  o alinhamento e gera longas perdas falsas, e é quadrático numa fonte do tamanho da CLT.
  5-gramas não dependem da ordem, o que é certo para checar *se* o texto sobreviveu; a ordem
  dentro do item é trabalho das checagens de forma.
- **Busca exata de cada item no texto bruto:** falha em toda diferença normalizada (títulos
  em caixa de frase, hifens reunidos, tabelas reconstruídas) e não diz nada sobre texto que
  não está em item nenhum, que é o erro que importa.
- **Continuar lendo quadros linha a linha (ADR 0011):** serve para a única tabela da NR-10,
  cujas células saem em ordem de leitura. Os quadros da NR-12 têm marcas "X" cujo sentido é
  a coluna; em ordem de texto viram uma fileira de X sem cabeçalho. O `find_tables` lê a
  grade que o PyMuPDF já detecta; só roda onde há título de quadro.
- **Quadros como chunks à parte, fora da árvore de itens:** exigiria um segundo esquema de
  refs; um item `Anexo XI:Quadro I` cabe na checagem de citações que já existe.
- **Confiar nas localizações e citações do gabarito externo:** duas de 96 localizações da
  NR-12 apontavam uma frase impressa duas vezes (Anexo VI 7.2.1.2 e Anexo VII 2.9); uma
  amostra com citação inventada teve 0,43. Perguntas sem verificação mediriam o gabarito, não
  o sistema.
- **Um LLM para comparar citações:** custa dinheiro por pergunta e não é determinístico; o
  casamento normalizado decidiu todos os casos vistos até agora.

## Consequências

- Auditoria depois das correções (`eval/audit.md`): cobertura NR-10 97,27%, NR-11 99,61%,
  NR-12 99,74%, CLT 99,73%, toda palavra perdida classificada como ruído; nenhum suspeito
  listado. Na extração anterior às correções, a mesma auditoria lista todos os erros acima.
- NR-12: 1042 itens (eram 1054): o Anexo I tem 11 itens nas partes A e B; 10 subtítulos e 4
  campos de formulário deixaram de ser itens; o formulário e dois quadros passaram a ser.
  1028 chunks estruturais e 400 fixos. CLT: 1836 dispositivos.
- Avaliação depois da recarga: busca padrão sem mudança (recall@5 0,91, MRR@10 0,83, nenhuma
  pergunta mudou de posição); MRR híbrido 0,69 para 0,72; MRR das janelas fixas 0,77 para
  0,74 (as janelas depois do texto alterado se deslocaram). Agente: recuperou 0,98, citou
  0,98, nenhuma citação inválida.
- Cada linha de quadro repete o título do quadro, para que um chunk cortado no meio ainda
  diga o que é; o custo é texto mais longo. O item do formulário é texto cru, mantido para
  que as palavras sejam buscáveis.
- O `find_tables` depende da detecção de tabelas do PyMuPDF; um PDF novo com quadros
  desenhados de outro jeito precisa da checagem de tabela achatada da auditoria, que por isso
  fica no relatório.
- Gabarito externo, primeiros lotes (NR-10 e NR-12, 121 citações): 118 encontradas em ordem,
  3 citações de tabela encontradas em qualquer ordem, nenhuma inventada, nenhuma perda de
  extração.
