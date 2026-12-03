# Prompt for the external answer key (phase 9)

Paste the setup message once, with the files attached, then send one batch message at a
time. Save each batch's answer as `eval/external/<batch>.jsonl` (for example
`eval/external/nr12-body.jsonl`). Plain JSONL, one object per line, no code fence.

Files to attach (from `data/raw/`): `nr-10.pdf`, `nr-11.pdf`, `nr-12.pdf`, `clt.htm`. They
are the exact versions the index was built from; do not let the model fetch other versions.

The prompt is in Portuguese because the corpus and the questions are.

## Setup message

```text
Você vai montar um gabarito de avaliação para um sistema de perguntas e respostas sobre
normas trabalhistas brasileiras. Os arquivos anexos são a única fonte: NR-10, NR-11 e NR-12
(PDFs) e a CLT (HTML do Planalto). Não use conhecimento externo, nem outras versões das
normas.

Regras de conteúdo:
1. Use apenas texto em vigor. Ignore texto tachado, itens ou artigos marcados como
   "Revogado", "Revogada", "VETADO" ou com vigência encerrada.
2. Cada pergunta deve ser respondível pelo texto anexado, e a resposta deve sair de um ou
   poucos dispositivos (item, subitem, artigo, parágrafo, termo de glossário, linha de
   tabela).
3. O campo "quote" é uma cópia LITERAL do documento, caractere por caractere: pelo menos uma
   frase completa, no máximo 400 caracteres. Não corrija, não resuma, não junte trechos
   distantes. Se a resposta depende de dois dispositivos, use dois objetos em "evidence".
4. O campo "location" diz onde o trecho está, do jeito que o documento numera:
   "NR-12, item 12.5.1", "NR-12, Anexo VIII, item 2.7", "NR-12, Anexo IV (Glossário),
   termo 'Zona de perigo'", "NR-10, Anexo II, tabela, faixa de tensão 13,8 kV",
   "CLT, art. 59, § 2º", "CLT, art. 482, alínea f". Se não tiver certeza do número, escreva
   o que tiver certeza e deixe o trecho literal fazer o resto; não invente números.
5. "answer" é a resposta correta em 1 a 3 frases, só com o que o trecho diz, incluindo
   valores, prazos e unidades exatamente como no texto.

Regras de forma das perguntas:
6. Misture os tipos e marque cada um em "kind":
   - "paraphrase" (pelo menos metade): como um trabalhador, técnico ou empregador
     perguntaria, com palavras diferentes das da norma, às vezes coloquiais ou com erros de
     digitação leves;
   - "vocabulary": usa os termos da própria norma;
   - "reference": cita o dispositivo ("o que diz o item 12.6.3?", "art. 143 da CLT").
7. Priorize trechos onde a extração de texto de um PDF costuma falhar e marque em "focus":
   "table" (linhas de tabela, quadros), "list" (alíneas, incisos, listas de requisitos),
   "definition" (glossário, definições), "figure" (legendas de figura), "page-break" (trecho
   que começa numa página e termina na outra), "numeric" (valores, distâncias, prazos,
   cargas horárias), "annex-start" (texto no começo de um anexo, antes do primeiro item
   numerado), "plain" (os demais).
8. Não repita o mesmo dispositivo em duas perguntas. Espalhe as perguntas pelo trecho pedido
   inteiro, do começo ao fim, não só pelas primeiras páginas.

Formato de saída: JSON Lines, um objeto por linha, sem texto antes ou depois, sem bloco de
código. Campos:
{"id": "<lote>-<nn>", "source": "NR-10|NR-11|NR-12|CLT", "question": "...",
 "kind": "paraphrase|vocabulary|reference", "focus": "...",
 "evidence": [{"location": "...", "quote": "..."}], "answer": "..."}

Para perguntas fora do escopo (só quando eu pedir), use "source": "none",
"kind": "out-of-scope", "evidence": [] e em "answer" diga por que os anexos não respondem.

Confirme que entendeu e espere o primeiro lote.
```

## Batch messages

Send one at a time. If an answer stops early, reply "continue do id <last id>".

```text
Lote nr12-body: 30 perguntas sobre o corpo da NR-12 (itens 12.1 a 12.16 e seguintes, antes
do Anexo I). Ids nr12-body-01 a nr12-body-30.
```

```text
Lote nr12-annex-a: 30 perguntas sobre os Anexos I a VI da NR-12, pelo menos 4 por anexo, e
no Anexo IV (Glossário) pelo menos 6 termos diferentes. Ids nr12-annex-a-01 a 30.
```

```text
Lote nr12-annex-b: 36 perguntas sobre os Anexos VII a XII da NR-12, 6 por anexo. Ids
nr12-annex-b-01 a 36.
```

```text
Lote nr10: 32 perguntas sobre a NR-10: 16 do corpo, 8 do Glossário e 8 dos anexos, cobrindo
todos os anexos que existirem no PDF (diga num objeto extra com "source": "note" quais
anexos você encontrou e seus títulos). Ids nr10-01 a 32.
```

```text
Lote nr11: 30 perguntas sobre a NR-11: 15 do corpo e 15 do Anexo I. Ids nr11-01 a 30.
```

```text
Lote clt: 40 perguntas sobre a CLT, espalhadas por todos os títulos. Inclua pelo menos 8
sobre artigos com letra (59-A, 457-A etc.), parágrafos com letra (§ 1º-A), incisos ou
alíneas. Ids clt-01 a 40.
```

```text
Lote oos: 15 perguntas fora do escopo: assuntos vizinhos que os anexos NÃO cobrem (outras
NRs, previdência, valores atualizados por lei externa, legislação de outros países,
perguntas sobre artigos ou itens que não existem). Ids oos-01 a 15.
```

## Why not NotebookLM for this

NotebookLM answers from sources with real quotes, but it writes in chat-length replies (no
200-line file), tends to summarize instead of copying, and it is already the comparison
baseline in the README: the same tool would write the answer key and be compared against
it. Use it afterwards, optionally, to answer a sample of these questions and compare.
