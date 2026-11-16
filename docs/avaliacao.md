# INOVA-RAG — Arquitetura da avaliação de qualidade

> Status: **proposta** (16/11/2026), para apresentar ao professor. Números de meta são hipóteses a calibrar.
> Escopo: fase 1 (busca de descoberta). Auditoria (contagens, listas exaustivas) fica para a fase 2.

## 1. Objetivo

Responder três perguntas, nesta ordem:

1. **O sistema acha a patente certa?** (recuperação)
2. **O que ele diz sobre ela é fiel ao documento?** (geração: resposta e resumo simples)
3. **Ele serve para o uso real?** (tempo, custo, comportamento quando não há resposta)

E usar as respostas para **decidir** o que está em aberto: Gemini × BGE-M3, tamanho/sobreposição de
trechos (300/50 hoje), número de trechos enviados ao LLM (k), radicalização e pesos do BM25.

Princípio: cada erro precisa ter um "endereço". Se a resposta final está errada, a avaliação tem que
dizer se foi o dado (PDF/seções), a busca ou o LLM. Por isso as camadas são medidas separadamente.

## 2. Visão geral

```
                 ┌───────────────────────────────────────────┐
                 │ 0. Conjunto de avaliação                  │
                 │ perguntas + patentes esperadas            │
                 │ (dev / teste congelado, negativos, tipos) │
                 └──────────────────┬────────────────────────┘
        ┌───────────────────────────┼───────────────────────────┐
        ▼                           ▼                           ▼
┌──────────────────┐   ┌────────────────────────┐   ┌──────────────────────┐
│ 1. Dados         │   │ 2. Recuperação         │   │ 3. Geração           │
│ (funil, etapa 9) │──▶│ achou a patente?       │──▶│ resposta fiel?       │
│ lista→PDF→MD→    │   │ Hit@1, Recall@5, MRR   │   │ fidelidade, citação, │
│ seções→trechos   │   │ por tipo de pergunta   │   │ abstenção, status    │
└──────────────────┘   └────────────────────────┘   └──────────────────────┘
        │                           │                           │
        └───────────────┬───────────┴───────────────┬───────────┘
                        ▼                           ▼
            ┌───────────────────────┐   ┌───────────────────────┐
            │ 4. Sistema            │   │ 5. Revisão humana     │
            │ latência p50/p95,     │   │ InovaUFRJ + grupo     │
            │ tokens, custo         │   │ calibra o juiz LLM    │
            └───────────┬───────────┘   └───────────┬───────────┘
                        └─────────────┬─────────────┘
                                      ▼
                 ┌───────────────────────────────────────────┐
                 │ 6. Experimentos comparativos (no dev)     │
                 │ linha de base BM25 → vetor → híbrida;     │
                 │ BGE-M3 × Gemini; trechos; k               │
                 └──────────────────┬────────────────────────┘
                                    ▼
                 ┌───────────────────────────────────────────┐
                 │ 7. Rodada final no TESTE + relatório      │
                 │ critérios de aceitação → decisão          │
                 └───────────────────────────────────────────┘
```

## 3. O que já temos e onde cada peça se encaixa

| Já existe | Papel na avaliação |
|---|---|
| `src/buscar.py` com modos `palavras`, `vetor`, `hibrida` (RRF, k=60) | O "sistema sob teste" da camada 2; trocar `modo`/`modelo` gera as configurações comparadas |
| `src/embeddings.py` (BGE-M3, guarda `modelo` junto do vetor) | Permite comparar A × B sem refazer o resto; falta o modelo Gemini |
| `src/s05_chunks.py --palavras --sobreposicao` (parâmetros gravados em `chunks.parametros`) | Gera as variações de trecho para o experimento |
| `tests/perguntas_rascunho.csv` + célula do painel (Hit@1, top 3, MRR) | Molde do formato; **não** serve como conjunto final (perguntas do assistente, 10 patentes distintas) |
| Tabela `falhas`, contagens por etapa, regra "limpar não perde reivindicação" | Base da camada 1 (funil) |
| Status só da RPI (`historico_status`, `status_atual`) | Permite checar de forma **automática** se a resposta inventou status |

## 4. Camada 0 — Conjunto de avaliação

É a peça que decide se os números valem algo.

### 4.1 Pré-requisito: acervo com concorrência
Com 10 patentes de assuntos diferentes, qualquer método acerta. A avaliação só é feita depois de
escalar para **≥ 50 patentes**, incluindo grupos de patentes de assunto **parecido** (ex.: várias de
energia, várias de fármacos) para que exista patente "quase certa" competindo com a certa.

### 4.2 Quem escreve e como
| Fonte | Como | Por quê |
|---|---|---|
| InovaUFRJ | perguntas que empresas/pesquisadores já fizeram a eles | é o uso real; maior peso |
| Grupo (escrita "às cegas") | quem escreve vê **só o título e o resumo simples**, nunca o texto completo | evita copiar o vocabulário exato do documento, o que infla a busca por palavras |
| Grupo (negativos) | perguntas sobre temas que **não** existem no acervo | mede se o sistema sabe dizer "não encontrei" |

Ninguém escreve perguntas para a patente que ele próprio mais mexeu no pipeline.

### 4.3 Tipos de pergunta (cada pergunta recebe um)
- `tecnica` — usa os termos do documento ("levitação magnética para transporte").
- `leiga` — linguagem de quem não é da área ("trem que flutua com ímãs").
- `problema` — descreve a necessidade, não a solução ("como reduzir contaminação em aparelho de apneia").
- `aplicacao` — setor/uso ("tecnologias para indústria de petróleo").
- `negativa` — sem patente certa no acervo.

Resultados são sempre mostrados **por tipo**: um sistema pode ir bem em `tecnica` e mal em `leiga`, e é
exatamente aí que BM25 × vetor se diferenciam.

### 4.4 Tamanho e divisão
- Meta: **~2–3 perguntas por patente**, mínimo ~100 perguntas, das quais ~15% negativas.
- Divisão **dev (70%) / teste (30%)**, sorteada por patente (todas as perguntas de uma patente caem no
  mesmo lado). Todo ajuste é feito no dev. O teste é rodado **uma vez**, no fim, com a configuração
  escolhida. Ajustar no mesmo conjunto em que se mede infla o resultado.

### 4.5 Formato — `tests/avaliacao/perguntas.csv`
```
id,pergunta,tipo,relevantes,conjunto,autor,fonte,observacao
q001,trem que flutua com ímãs,leiga,BR1020220205353,dev,ana,grupo,
q002,remédio para câncer de pele,negativa,,teste,joao,grupo,não existe no acervo
q003,energia de rios,aplicacao,BR1020220152829:2;BR1020240274890:1,dev,inova,inova,
```
`relevantes`: lista `pedido[:grau]` separada por `;`. Grau 2 = é a resposta; 1 = relacionada. Sem grau = 2.

## 5. Camada 1 — Dados (funil, etapa 9)

Pergunta: **onde as patentes se perdem antes de chegar à busca?**

| Medida | Como |
|---|---|
| Funil | nº de patentes em cada etapa: lista → PDF → MD → seções sem falha → trechos → vetor |
| Falhas por motivo | contagem da tabela `falhas` por `etapa`/`erro` |
| Regressão | reivindicações por patente não podem cair entre execuções (já é regra da etapa 3) |
| Conferência manual | 5–10 patentes sorteadas a cada mudança de regra; checklist: resumo correto, nº de reivindicações, independentes, descritivo sem capa |

Se uma pergunta falha na camada 2 e a patente esperada **não está no índice**, o erro é da camada 1,
não da busca. O relatório marca esses casos à parte.

## 6. Camada 2 — Recuperação

Unidade: **patente** (a busca agrupa trechos por patente). Corte padrão: top 10.

| Métrica | O que diz | Uso |
|---|---|---|
| **Hit@1** | a certa veio em 1º? | experiência do usuário |
| **Recall@5** | a certa está entre as 5 mostradas? | **métrica principal** (é o que a tela mostra) |
| **MRR@10** | em média, quão alto ela aparece | desempate entre configurações |
| nDCG@10 | só para perguntas com várias relevantes (graus 1 e 2) | secundária |
| Evidência no trecho | algum dos 2 trechos exibidos contém a informação que responde? (anotado à mão numa amostra) | mede se o chunking ajuda o LLM, não só o ranking |
| Rejeição de negativos | nas negativas, a nota do 1º colocado fica abaixo de um limiar? | calibra quando dizer "não encontrei" |

### 6.1 Configurações comparadas (no dev)
1. **Linha de base:** `palavras` (BM25). Tudo é comparado contra ela.
2. `vetor` com BGE-M3.
3. `vetor` com embedding do Gemini (quando o modelo da API do grupo for confirmado).
4. `hibrida` (RRF) com o melhor vetor.
5. Variações de trecho: `p200_s30`, `p300_s50` (atual), `p500_s80`.
6. Pequenos ajustes: peso do cabeçalho, com/sem radicalização (se instalarmos um radicalizador).

Muda-se **um fator por vez** a partir da melhor configuração anterior.

### 6.2 Quando uma diferença é real
Com ~70 perguntas no dev, 2–3 pontos de Recall podem ser sorte. Para cada par de configurações:
diferença por pergunta, **intervalo de confiança por bootstrap** (1.000 reamostragens das perguntas).
Só se declara "B é melhor que A" se o intervalo da diferença não incluir zero. Empate → fica a mais
simples/barata.

## 7. Camada 3 — Geração

Duas saídas diferentes, avaliadas separadamente.

### 7.1 Resposta à pergunta (RAG)
Entrada do LLM: pergunta + k trechos recuperados. Para isolar o LLM, avalia-se também com os trechos
**ideais** (da patente certa); assim, erro com contexto ideal = culpa do LLM.

| Critério | Definição | Como medir |
|---|---|---|
| **Fidelidade** | toda afirmação está apoiada nos trechos enviados | juiz LLM por afirmação + amostra humana |
| **Citação correta** | o pedido citado está entre os recuperados **e** é relevante | automático (regex do número + gabarito) |
| **Relevância** | responde ao que foi perguntado | juiz LLM, escala 1–3 |
| **Abstenção correta** | nas negativas, diz que não encontrou; nas positivas, não se abstém à toa | automático (frase padrão de abstenção) |
| **Status nunca do LLM** | se a resposta menciona concedida/pedido/extinta, tem que bater com `status_atual` | automático; **qualquer** erro reprova |
| **Sem opinião jurídica** | não afirma alcance de proteção, validade, infração | lista de expressões proibidas + juiz LLM |

### 7.2 Resumo simples (etapa 6)
Gerado 1× por patente a partir do resumo + 1ª reivindicação.

| Critério | Como medir |
|---|---|
| Fidelidade (nada que não esteja na fonte) | juiz LLM + revisão InovaUFRJ |
| Clareza para leigo | rubrica 1–3 da InovaUFRJ; apoio: tamanho médio das frases |
| Sem opinião jurídica / sem status | mesmos testes automáticos de 7.1 |

### 7.3 Juiz LLM e calibração humana
- Juiz = Gemini com prompt de rubrica separado, temperatura 0; guardar modelo e versão do prompt.
- **Calibração:** duas pessoas do grupo anotam a mesma amostra de ~30 respostas; mede-se a
  concordância entre elas e entre elas e o juiz (kappa de Cohen). Só se confia no juiz para o resto
  se a concordância juiz × humanos for parecida com humano × humano. Senão, a avaliação é humana.
- InovaUFRJ revisa ~10–20% dos resumos simples (amostra sorteada, estratificada por área).

## 8. Camada 4 — Sistema

| Medida | Como | Meta inicial |
|---|---|---|
| Latência da busca (palavras / vetor / híbrida) | p50 e p95 sobre todas as perguntas, modelo já carregado | p95 < 1 s |
| Latência da resposta completa (busca + Gemini) | p50 e p95 | p95 < 10 s |
| Tokens e custo por consulta | contagem da API | registrar; comparar k |
| Custo de indexação | tempo por patente nas etapas 2–7 | registrar (decide BGE-M3 local × API) |

Medidas sempre na mesma máquina, com o hardware anotado no relatório (GPU ou não).

## 9. Critérios de aceitação (proposta, no conjunto de TESTE)

| Critério | Meta |
|---|---|
| Recall@5 geral | ≥ 0,85 |
| Recall@5 em perguntas `leiga` | ≥ 0,75 |
| MRR@10 | ≥ 0,70 |
| Fidelidade das respostas | ≥ 95% das afirmações apoiadas |
| Citação correta | ≥ 95% |
| Status inventado ou errado | **0 casos** |
| Abstenção correta nas negativas | ≥ 80% |
| Latência p95 da resposta | < 10 s |

Metas a confirmar com o professor e a InovaUFRJ antes da rodada final, **não** depois de ver o resultado.

## 10. Como roda (componentes a criar)

```
tests/avaliacao/perguntas.csv          # conjunto (seção 4.5)
tests/avaliacao/anotacoes_humanas.csv  # amostras anotadas (camadas 2 e 3)
src/s09_verificacao.py                 # camada 1: funil + falhas
src/avaliar_busca.py                   # camada 2: roda buscar.buscar() por configuração
src/avaliar_respostas.py               # camada 3: gera respostas, checagens automáticas, juiz LLM
logs/avaliacao/<data>_<config>.csv     # uma linha por pergunta: posição, notas, latência, juiz
logs/avaliacao/resumo.csv              # uma linha por execução: métricas agregadas + parâmetros
notebooks/gerar_painel.py              # nova seção "Avaliação": tabelas por tipo e comparação A × B
```
Regras (mesmas do pipeline): idempotente, `--conjunto dev|teste`, `--config`, e toda execução grava os
parâmetros usados (modo, modelo de embedding, `chunks.parametros`, k, versão do prompt) junto do
resultado, para que qualquer número do relatório possa ser refeito.

`--conjunto teste` exige `--final` explícito, para ninguém rodar o teste por engano durante os ajustes.

## 11. Ordem de execução

1. Escalar o acervo para ≥ 50 patentes com grupos de assuntos parecidos.
2. Escrever o conjunto (seção 4), dividir dev/teste e congelar o teste.
3. `s09` (funil) + `avaliar_busca.py` com a linha de base BM25.
4. Experimentos de recuperação no dev (seção 6.1), com intervalos de confiança.
5. Resposta e resumo com o Gemini + `avaliar_respostas.py` + calibração do juiz.
6. Fixar metas com professor/InovaUFRJ → rodada única no teste → relatório.

## 12. Limitações conhecidas

- Perguntas escritas pelo grupo tendem a usar o vocabulário que o grupo já conhece; por isso o peso
  das perguntas da InovaUFRJ e a escrita "às cegas".
- O juiz LLM pode favorecer textos do próprio Gemini; daí a calibração humana.
- O Gemini não é totalmente determinístico mesmo com temperatura 0; métricas de geração são
  reportadas com a amostra e o modelo/versão usados.
- Recall@k não garante completude: a avaliação não vale para perguntas de "quantas/todas" (fase 2).
