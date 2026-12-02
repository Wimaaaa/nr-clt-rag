# ADR 0004: Fontes oficiais e indexação só do texto vigente

- **Status:** aceita (implementação da CLT parcial, ver `docs/plan.md`)
- **Data:** 2026-12-02

## Contexto

- As NRs vigentes são publicadas pelo MTE em PDF consolidado, em páginas por norma a partir de
  <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho/seguranca-e-saude-no-trabalho/ctpp-nrs/normas-regulamentadoras-nrs>.
- A NR-10 tem duas versões publicadas: a de 2019 (vigente até 31/05/2027) e a da Portaria MTE
  nº 737/2026, que entra em vigor em 01/06/2027.
- A CLT compilada do Planalto (<https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452.htm>)
  mostra redações revogadas ao lado das vigentes: riscadas com `<strike>`, riscadas com CSS
  `text-decoration: line-through`, ou marcadas como "Vigência encerrada". O arquivo é
  windows-1252 sem charset declarado.
- Um RAG que indexa redação revogada cita lei que não vale mais, e a citação parece correta.

## Decisão

- Baixar de fonte oficial e guardar o original em `data/raw/` (fora do git), com SHA-256,
  data de download, versão e vigência em `data/sources.json` (no git).
- Indexar **só o texto vigente na data da carga**. NR-10: versão de 2019, com
  `valid_until = 2027-05-31`.
- Na CLT, descartar redações riscadas (`<strike>`, `<s>`, `<del>` e CSS `line-through`) e
  redações com vigência encerrada. Anotações como "(Redação dada pela Lei nº 13.467, de 2017)"
  saem do texto e vão para os metadados.
- Usar o texto do Planalto e do MTE como referência prática; o oficial é o Diário Oficial.

## Alternativas consideradas

- **Indexar todas as versões com intervalo de vigência e filtrar pela data da pergunta:** é o
  correto para um sistema jurídico real e permitiria responder "o que valia em 2016". Fica
  fora do prazo; a NR-10 de 2027 é o caso de teste natural se for feito.
- **Usar fontes secundárias (sites de legislação comentada):** HTML mais limpo, mas sem
  garantia de atualização e sem a autoridade da fonte oficial.

## Consequências

- Recarregar quando uma norma mudar: comparar o hash em `sources.json` revela a mudança.
- Em 01/06/2027 a NR-10 indexada deixa de valer.
- Artigos inteiramente revogados não são indexados; o sistema não responde "o art. X foi
  revogado".
