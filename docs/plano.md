# Plano e estado

Fonte do estado do projeto e handoff entre sessões. Decisões e alternativas ficam nas
[ADRs](adr/README.md). Atualize este arquivo ao fim de cada sessão: substitua o estado,
não acrescente diário.

**Prazo:** versão apresentável até 04/12/2026 à noite. Se o tempo apertar, corte nesta ordem:
interface, NR-10/NR-11, comparação de modelos de embedding. Nunca corte a avaliação.

## Fases

| Fase | Escopo | ADRs | Estado |
|---|---|---|---|
| 1. Fundação | banco, schema, download com hash, ledger | 0001, 0002, 0006 | concluída |
| 2. NR-12 | extração, chunking estrutural e fixo, carga, busca vetorial | 0003, 0004, 0005 | concluída |
| 3. CLT | extração, chunking por artigo, carga | 0003, 0004 | **em andamento** |
| 4. Busca híbrida | busca textual, RRF (k = 60), atalho por referência, filtro por norma | a escrever | pendente |
| 5. Avaliação | `eval/perguntas.jsonl` (20 a 30), recall@5 e MRR em 4 configurações | a escrever | pendente |
| 6. NR-10 e NR-11 | extração com `extract_nr`, carga | 0003, 0004 | pendente |
| 7. Agente | LangGraph, `buscar_trechos` e `obter_item`, citações, recusa | a escrever | pendente |
| 8. Publicação | README com diagrama, métricas e limitações; repositório público | — | pendente |

## Estado em 2026-12-02, noite

**Verificado:**
- Supabase: Postgres 17.12, pgvector 0.8.2; tabelas `fontes`, `chunks`, `uso_modelo`.
- `data/fontes.json`: NR-10 (2019), NR-11 (2016), NR-12 (Portaria MTE 344/2024), CLT, com hash.
- NR-12: 1014 itens extraídos (corpo, 12 anexos, glossário com 135 termos); 997 chunks
  estruturais e 395 fixos carregados com embedding.
- Busca vetorial (`python -m src.retrieval.vetorial "pergunta"`) devolve os itens 12.6.x para
  "parada de emergência" e o Anexo VIII para "prensas".
- Ledger: US$ 0,0049 gastos (carga da NR-12).
- CLT: `extract_clt` gera 837 artigos com título, capítulo e seção, sem redações riscadas.

**Pendente na fase 3 (CLT):**
1. Descartar redações com **"Vigência encerrada"**: aparecem sem risco, ao lado da vigente, em
   79 artigos (ex.: arts. 153, 155, 158, 200). Inspecionar o HTML de um deles antes de escolher
   a regra.
2. Depois do item 1, conferir os dispositivos ainda repetidos (arts. 153, 429, 570, 832, 879,
   896) e o art. 401 ("Art." no meio do texto). O diagnóstico está no fim desta seção.
3. Chunking da CLT em `chunk.py`: um chunk por artigo (caput + parágrafos); acima de 400 tokens,
   dividir por parágrafo repetindo o caput. `ref` do chunk é o artigo; `metadata.refs` lista os
   dispositivos (`art. 59, § 2º`). Baseline fixo como na NR-12.
4. Carregar: `python -m src.index.load CLT`.
5. Definir se o escopo é a CLT inteira (cerca de 840 artigos, custo de centavos) ou só os
   títulos de jornada, férias, SST e negociação coletiva. Recomendação: inteira.

**Armadilhas já resolvidas (não reintroduzir):**
- O `.env` precisa prevalecer sobre variáveis do Windows (`load_dotenv(override=True)`).
- A NR-12 vigente foi renumerada em 2019: o item `12.38` do esboço original não existe. Tirar
  as referências esperadas da avaliação do texto extraído.
- CLT: "Art. . 154" (ponto duplicado na fonte), "TíTULO VI" (í minúsculo com CSS uppercase),
  nome de título em `<h5>`, `<sup>o</sup>` como ordinal, quadros anexos depois do art. 922.
- No Git Bash do Windows, heredoc com caracteres não ASCII corrompe o texto. Para editar
  arquivos, use a ferramenta de edição, não scripts por heredoc.

**Diagnóstico da CLT (rodar após cada mudança em `extract_clt.py`):**

```python
import json, collections
A = [json.loads(l) for l in open("data/interim/clt.jsonl", encoding="utf-8")]
repetidos = [(a["ref"], r) for a in A
             for r, n in collections.Counter(d["ref"] for d in a["dispositivos"]).items() if n > 1]
art_no_meio = [a["ref"] for a in A
               if any(l.startswith("Art. ") for d in a["dispositivos"] for l in d["texto"].split("\n")[1:])]
encerrada = [a["ref"] for a in A if any("Vigência encerrada" in d["texto"] for d in a["dispositivos"])]
print(len(A), repetidos, art_no_meio, len(encerrada))
```

Esperado ao fim da fase 3: listas vazias e `encerrada == 0`.

## Prompt para a próxima sessão

```text
Leia AGENTS.md e docs/plano.md em C:\WS\nr-clt-rag e continue a fase 3 (CLT) pelos itens
pendentes. Explique as decisões no caminho; quero aprender chunking e busca na prática.
```
