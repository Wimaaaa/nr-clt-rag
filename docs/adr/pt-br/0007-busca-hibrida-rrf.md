# ADR 0007: Busca híbrida com RRF, full-text sem acentos e atalho por referência exata

- **Status:** aceita; a fusão como padrão foi substituída pela [0009](0009-busca-padrao-vetor-e-atalho.md)
  (o atalho e a configuração do full-text continuam valendo)
- **Data:** 2026-12-02

## Contexto

A busca vetorial acha paráfrases ("vender parte das férias" -> art. 143, que diz "converter
1/3 … em abono pecuniário"), mas é fraca no vocabulário exato da norma e em referências: o
embedding de "o que diz o art. 59-A?" quase não carrega significado. O full-text é o oposto.
Usuários também citam dispositivos diretamente ("art. 482", "item 12.6") e muitas vezes
digitam sem acento.

## Decisão

- **Full-text** sobre `chunks.tsv` com uma configuração de busca `pt_unaccent`: primeiro as
  stopwords (`pt_stop`), depois `unaccent`, depois o stemmer português (migrações 003 e 004).
  A ordem importa: a lista de stopwords tem acentos, então com `unaccent` primeiro "não"
  virava o lexema `nao` e casava com 1119 de 2908 chunks. A pergunta passa por `plainto_tsquery` com a
  mesma configuração e seus lexemas são unidos com **OR**; `ts_rank_cd` ordena os resultados.
- **Fusão por Reciprocal Rank Fusion**, `score = Σ 1 / (60 + posição)`, sobre os 20 primeiros
  de cada lista (vetorial e full-text), com os mesmos filtros de estratégia e norma.
- **Atalho por referência exata:** as referências da pergunta são normalizadas para o formato
  de `metadata.refs` (`art. 1º`, `art. 59-A, § 2º`, `12.6.1`, `Anexo VIII:2.7`) e comparadas
  por igualdade com essa lista. A ref mais específica é tentada primeiro (parágrafo, depois
  artigo); um título de seção de NR sem chunk próprio (`12.6`) cai para os filhos (`12.6.%`,
  com o ponto). Os resultados são **fixados antes** da lista fundida, não entram na fusão.
- Sufixo de letra só com hífen colado (`59-A`, `§ 1º-A`), como na extração.
- `--mode vector|fulltext|hybrid` e `--no-refs` existem para a avaliação comparar.

## Alternativas consideradas

- **AND entre os termos** (`websearch_to_tsquery`): "qual o limite de horas extras por dia"
  casou 1 chunk e "posso vender parte das férias", 0.
- **Configuração `portuguese` pura:** "ferias" vira `fer` e "férias" vira `fér`; a pergunta sem
  acento pôs o art. 852-H e o Anexo IV da NR-12 em primeiro.
- **Soma ponderada dos scores:** cosseno (~0,3–0,7) e `ts_rank_cd` (sem teto) estão em escalas
  diferentes que variam por pergunta; calibrar pesos exige um conjunto de avaliação que ainda
  não temos. O RRF usa só posições e tem um parâmetro com padrão conhecido.
- **Chunks referenciados como terceira lista do RRF:** um dispositivo citado é intenção
  explícita; fundido com duas listas que podem não contê-lo, valeria ~1/61 e poderia ficar
  abaixo de outros resultados.
- **Prefixo em `ref`:** `ref like 'art. 59%'` devolve os arts. 590–599.
- **Extensão BM25 (`pg_search`, `pg_textsearch`):** pesos de termos melhores, mas indisponível
  no Supabase gratuito; `ts_rank_cd` basta com cerca de 3000 chunks.

## Consequências

- Cada consulta híbrida custa uma chamada de embedding (no ledger); `--mode fulltext` não custa.
- `tsv` e o índice GIN foram recriados pela migração 003; `sql/schema.sql` contém a configuração.
- `ts_rank_cd` sem normalização por tamanho: chunks longos acumulam mais ocorrências. Se isso
  atrapalha, a avaliação dirá.
- Numa pergunta que é só uma referência, os resultados depois dos fixados são ruído; a
  ferramenta `get_item` do agente (fase 7) cobre esse caso.
- Referência a anexo sem NR citada busca em todas as NRs (hoje só a NR-12 tem anexos carregados).
- Chunks fixados mostram score 1,0; é um marcador, não comparável aos scores do RRF.
- A negação se perde no full-text ("não" é stopword): em "ao que não se aplica a NR-12?", o
  12.1.4 fica em 12º no full-text e em 3º após a fusão (1º no vetorial).

## Evidências

Verificação manual em 2026-12-02, estratégia estrutural (posição em cada lista entre parênteses):

| Pergunta | Primeiro resultado |
|---|---|
| posso vender parte das ferias | art. 143 (vetorial 1, full-text 7) |
| qual o limite de horas extras por dia | art. 59 (vetorial 1, full-text 1) |
| embriaguez habitual é justa causa? | art. 482 (vetorial 1, full-text 1) |
| botão de parada de emergência precisa ser vermelho? | 12.6.3 (vetorial 1, full-text 2) |
| o que diz o item 12.6 | 12.6.1, 12.6.1.1, … (atalho, filhos) |
| item 2.7 do Anexo VIII | Anexo VIII:2.7 (atalho) |

Os casos de parsing de referências estão em `tests/test_ref_lookup.py`. A comparação
quantitativa (recall@5, MRR) é a fase 5.
