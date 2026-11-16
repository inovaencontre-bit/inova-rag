# INOVA-RAG — Contexto completo do projeto (para conversar com outro Claude)

> Situação em **16/11/2026**. Documento escrito para ser colado no início de uma conversa nova.
> Legenda de confiança: ✅ verificado no sistema · ⚠ estimativa/extrapolação · ❓ não verificado.
> **Este texto não contém senhas nem chaves.** Não cole nenhuma no chat.

## 0. Como usar este documento (instrução para o Claude que ler isto)

- Quem pergunta é **estudante e leigo em computação**. Explique passo a passo, com analogias, e explique os termos técnicos.
- Você **não tem acesso ao código nem aos arquivos**; só a este texto. Se algo não estiver aqui, diga que **não sabe** em vez de supor.
- Antes de sugerir uma reestruturação, **pergunte o objetivo** e apresente alternativas com prós e contras. Diferencie o que é fato (✅) do que é opinião.
- O usuário quer **reestruturar** o projeto (ver seção 9) e vai fazer várias perguntas.

## 1. O projeto

**INOVA-RAG**: assistente em português para **encontrar e explicar patentes da UFRJ** (apoio: InovaUFRJ, o núcleo de inovação). Trabalho do **Grupo 4**, disciplina de IA (EEI005), UFRJ. LLM: **Gemini** (API fornecida pelo grupo, ainda sem chave testada). Interface do protótipo: design system "Encontra", em localhost, **depois** (existe uma pasta `frontend/` que não foi examinada).

Decisões já tomadas (do `CLAUDE.md` do projeto):
- **Fase 1 = busca de descoberta** (achar patentes a partir de uma pergunta). Consultas de **auditoria** ("quantas...", listas exaustivas) ficam para a **fase 2**, porque top-k de RAG não garante completude.
- **Corpus = "lista-semente"** da InovaUFRJ (define quais patentes entram). Hoje a lista é **provisória**, montada a partir da capa de 10 PDFs.
- PDFs têm **texto de verdade** (sem OCR). OCR só como contingência.
- **Status da patente (pedido/concedida/extinta) vem exclusivamente da RPI** (boletim semanal do INPI), **nunca de texto gerado por LLM**.
- Resumo em linguagem simples gerado pelo Gemini, 1× por patente, sem inventar e sem opinar sobre alcance jurídico.
- Embedding: comparar **(A) Gemini via API** × **(B) BGE-M3 local**; escolher na avaliação. Guardar sempre o nome do modelo junto do vetor.
- Tamanho/sobreposição de trechos (300/50 palavras) são **hipóteses a testar**.

## 2. Ambiente (✅)

Windows 11 · **Python 3.14.5** · GPU **NVIDIA RTX 3050 Laptop com 4 GB** · PDFs de patentes do INPI. Pasta do projeto é um **repositório git** (1 commit, sem remoto). `.gitignore` já exclui `.env`, `/data/`, `/db/`, `/logs/`, `*.zip`.

## 3. Arquitetura atual — o pipeline

```
PDF → Registro → 1 Metadados → 2 PDF→texto → 3 Limpeza → 4 Seções → 5 Trechos → 7 Índices → Busca
                                                                        │              (palavras + vetor)
                                                       6 Resumo (Gemini, não feito)   8 Status/RPI (não feito)   9 Avaliação (só plano)
```
Cada etapa é um programa em `src/`, **idempotente** (rodar de novo não duplica), aceita `--pedido X`, registra falhas.

| Etapa | O que faz | Estado |
|---|---|---|
| Registro (`gerar_lista_semente.py`) | lê a capa do PDF (campos numerados do INPI), padroniza o nº do pedido (`BR 10 2020 013081-1` → `BR1020200130811`), guarda `sha256` do arquivo; PDFs vão para `pdf_nao_lido` → `pdf_lido` ou `pdf_erro/<tipo>` | ✅ pronto |
| 1. Metadados | catálogo em tabela `patentes` | ⚠ parcial: falta lista oficial da InovaUFRJ e dados do INPI (concessão, link) |
| 2. PDF→texto (`s02`) | Markdown com **docling** e **pymupdf4llm** (comparados) | ✅ pronto; `marker` não testado |
| 3. Limpeza (`s03`) | tira rodapés, marcas de figura, `<br>`, etc. | ✅ pronto |
| 4. Seções (`s04`) | separa resumo, descritivo, reivindicações; marca independentes | ✅ pronto |
| 5. Trechos (`s05`) | corta em *chunks* | ✅ pronto |
| 7. Índices e busca (`s07`, `embeddings.py`, `buscar.py`) | índice de palavras + vetores BGE-M3; 3 modos de busca | ✅ pronto (falta modelo A/Gemini) |
| 6. Resumo simples (Gemini) | — | ❌ depende da chave da API |
| 8. Status (RPI) | — | ❌ depende de acesso ao boletim |
| 9. Avaliação | só o plano (`docs/avaliacao.md`) | ❌ precisa de ≥50 patentes e perguntas reais |

### Regras importantes de cada etapa (todas ✅ verificadas nas 10 patentes)

- **Limpeza:** regra de ouro = **nunca perder reivindicação**; o programa conta antes/depois e **recusa gravar** se cair. Lições: (1) texto dentro de blocos "picture text" do conversor **pode ser conteúdo legítimo** (já perdeu o início da reivindicação 6 de uma patente numa versão antiga); (2) hífen no fim da linha em português costuma ser **real** (`pode-se`, `pré-tratamento`), então mantém o hífen e só cola se a palavra colada já existir no documento; (3) o caractere `U+FFFD` entre palavras era separador, vira espaço.
- **Seções:** estrutura dos PDFs = capa → descritivo → REIVINDICAÇÕES → legendas dos desenhos → RESUMO (última página). Títulos *dentro* do descritivo **variam**, então descritivo = "tudo entre o fim da capa e o título REIVINDICAÇÕES". Reivindicações são achadas procurando "1.", "2.", "3."… **dentro do texto, em ordem** (os conversores colam/separam linhas de forma inconsistente). Falhas vão para a tabela `falhas` (fila de revisão manual).
- **Reivindicação independente (regra "b", escolhida pelo usuário em 16/11/2026):** não cita outra reivindicação **ou** abre uma categoria nova (ex.: "Método… com o sistema da reivindicação 1" é independente). Limitação: categoria = 1ª palavra, então "processo" e "método" contam como diferentes.
- **Trechos (chunks):** resumo = 1 trecho; **cada reivindicação = 1 trecho**; descritivo = até 300 palavras (contando a sobreposição), cortado entre parágrafos, com até 50 palavras de sobreposição em **frases inteiras**; subtítulo novo inicia trecho novo sem sobreposição. Cada trecho tem **cabeçalho** (pedido + título + seção). A etapa 5 **não regrava** trechos idênticos (regravar mudaria os ids e apagaria vetores).
- **Busca:** 3 modos — **palavras** (FTS5/BM25, ignora acentos, cabeçalho pesa 2×, sem radicalização), **vetor** (BGE-M3, cosseno), **híbrida** (RRF: soma de 1/(60+posição) das duas listas; nota da patente = nota do melhor trecho).

## 4. Números atuais (✅, 10 patentes de teste)

- **10 patentes**, **118 reivindicações** (**20 independentes**), **385 trechos** (10 resumos + 118 reivindicações + 257 do descritivo; mediana do descritivo 261 palavras, máx 300; média geral 189).
- **Conversores:** docling 9,1 s/patente (usa GPU), pymupdf4llm 6,8 s. Texto bruto: pymupdf4llm deixou 293 rodapés, 350 `<br>`; docling 0. Depois da limpeza a diferença quase some (435.272 × 429.888 caracteres, 1,2%). **Ainda não dá para dizer qual é o melhor.** O docling não leu 11 fórmulas.
- **Vetores:** BAAI/bge-m3, **1.024 dimensões**, normalizados (comprimento 1), float32 no banco; carregado em **float16** na GPU (em float32 transbordava os 4 GB: 95,6 s → 2,4 s para 32 trechos, cosseno ≥ 0,9998 contra float32). 385 vetores em ~93 s.
- **Semelhança entre vetores:** média 0,75 entre trechos da **mesma** patente, 0,50 entre patentes **diferentes**, mas a faixa entre diferentes vai de **0,28 a 0,82** (se sobrepõe).
- **Testes de busca** (patente certa em 1º lugar; **perguntas escritas pelo assistente, não por usuários reais**; só 10 patentes de assuntos bem distintos, logo teste fácil):

| Conjunto | Palavras | Vetor | Híbrida |
|---|---|---|---|
| Diretas (10) | 9 | 9 | 8 |
| Paráfrase, outras palavras (10) | **2** | **9** | 8 |
| Termos exatos (8) | 7 | 6 | 7 |

  Leitura: o vetor é indispensável para linguagem leiga; palavras ajuda em termos exatos; a híbrida é equilibrada mas ficou 1 abaixo do vetor puro em 2 dos 3 conjuntos. **Não é avaliação final.**
- ✅ **A nota da busca não serve para dizer "não encontrei"**: na híbrida, "remédio para câncer de pele" (sem resposta no acervo) recebeu a **nota máxima**; no vetor, "receita de bolo" (0,408) quase empata com pergunta legítima (0,407). A abstenção precisa vir de quem lê os trechos (o Gemini) ou de um reordenador.
- ✅ **Busca por titular/inventor não funciona** ("patentes da Vale"): esses dados estão só na tabela `patentes`, não nos trechos.
- ✅ Um **mapa 2D** dos vetores (PCA) **engana**: a pergunta caiu longe da patente que a busca de fato devolve. Resultado confiável = semelhança real com os vetores completos.

## 5. Supabase (✅ publicado e verificado em 16/11/2026)

- **Papel atual: espelho (cópia) do SQLite local.** O pipeline continua lendo/gravando em `db/inova.sqlite`; o programa `s10_publicar_supabase.py` copia para o Supabase (PostgreSQL 17, extensões `vector` e `unaccent`). Via `DATABASE_URL` no `.env` local (fora do git; usa o *Session pooler*, que funciona em IPv4).
- **Tabelas:** `patentes`, `secoes`, `reivindicacoes`, `chunks`, `embeddings` (coluna `vector(1024)` com índice HNSW), `falhas`. A coluna `chunks.fts` usa busca de texto em **português** (radicaliza e ignora acentos: `sensor` e `sensores` acham os mesmos 11 trechos; no SQLite eram 5 e 8).
- **Segurança:** RLS ligado com **só SELECT** para leitura; revogados os privilégios de escrita de `anon`/`authenticated` (por padrão o Supabase dá **todos**, inclusive TRUNCATE, que o RLS não bloqueia). Verificado: o papel de leitura lê tudo e tem inserir/alterar/apagar/esvaziar **bloqueados**.
- **A cópia é um espelho completo:** cada publicação faz TRUNCATE + reinserção numa transação. Se alguém editar dados direto no Supabase, perde na próxima publicação. Só uma pessoa deve publicar.
- **Bug que aconteceu (do assistente):** a 1ª cópia disse "Pronto" mas **não gravou nada**: a conexão estava numa transação implícita, o bloco de transação virou só ponto de salvamento e tudo foi desfeito ao fechar. Corrigido (`commit` explícito) e a verificação agora é feita **em conexão nova**. Lição: nunca validar uma gravação na mesma conexão que gravou.
- **Pendências de segurança:** a **senha do banco foi colada no chat** (e é fraca) → precisa ser **trocada** (Reset database password) e o `.env` atualizado. Não compartilhar o `.env` nem colocá-lo num `.zip`.
- O Supabase **guarda** vetores mas **não calcula** o vetor da pergunta: isso exige BGE-M3 local (≈2 GB) ou embedding por API (Gemini).
- ❓ Limites atuais do plano gratuito (espaço do banco, espaço de arquivos/Storage, pausa por inatividade) **não foram verificados**.

## 6. Plano de avaliação (`docs/avaliacao.md`, proposta de 16/11/2026) e a análise feita

Estrutura: camada 0 conjunto de perguntas (≥50 patentes, tipos técnica/leiga/problema/aplicação/negativa, escrita "às cegas", divisão dev 70%/teste 30% com o teste rodado **uma vez**); camada 1 dados (funil); camada 2 busca (Hit@1, **Recall@5** principal, MRR, nDCG); camada 3 geração (fidelidade, citação, abstenção, status, juiz LLM calibrado por humanos/kappa); camada 4 sistema (latência, custo); metas de aceitação; bootstrap para diferenças.

Avaliação do assistente: **estrutura boa** (camadas separadas, concorrência no acervo, teste congelado, bootstrap, checagem automática de status). **Ajustes sugeridos (ainda não aplicados ao arquivo):** (1) rejeição de negativos por **limiar de nota não funciona** (ver seção 4); (2) o arquivo lista `historico_status`/`status_atual` como "já existe", mas **não existem** (etapa 8 não feita); (3) a camada 3 avalia peças **inexistentes** (geração de resposta, resumo simples); (4) com teste de ~30 perguntas, **uma pergunta** decide se passa a meta de 0,85 → escrever metas com intervalo ou aumentar o teste; (5) faltam o tipo "titular/inventor" e a forma de comparar tamanhos de trecho (hoje a tabela `chunks` guarda **uma** configuração por vez; seria um banco por configuração); (6) dividir em **duas entregas**: agora camadas 1 e 2 (`s09` e `avaliar_busca.py`), depois a camada 3.

## 7. Arquivos principais (✅)

```
CLAUDE.md                     decisões e lições do projeto (documento vivo, longo)
lista_semente.csv             lista provisória (com sha256 e data de registro)
env.exemplo / .env            modelo de segredos / segredos locais (NÃO versionado)
sql/supabase_schema.sql       esquema do Supabase (tabelas, vetores, RLS, revogações)
src/  gerar_lista_semente.py  s02_pdf_to_md.py  s03_limpeza.py  s04_secoes.py  s05_chunks.py
      s07_indices.py  embeddings.py  buscar.py  db.py  s10_publicar_supabase.py
data/ pdf_nao_lido/ pdf_lido/ pdf_erro/<tipo>/  md/<conversor>/  md_limpo/<conversor>/   (fora do git)
db/inova.sqlite               banco local, 3,4 MB (fora do git)
notebooks/ painel_inova.ipynb (números e comparações) · workflow.ipynb (1 patente passo a passo)
           — ambos GERADOS por gerar_painel.py / gerar_workflow.py (editar o gerador, não o .ipynb)
tests/ perguntas_rascunho.csv  perguntas_parafrase.csv      docs/ avaliacao.md, guia em PDF p/ leigos
```
Arquivos que **não** foram criados pelo assistente e **não foram lidos**: `frontend/`, `inova-rag-compartilhar.zip` (contém o código, não vi dados), PDFs/pptx em `docs/` sobre a avaliação.

## 8. Problemas de ambiente já conhecidos (✅)

- No Windows/Python 3.14, **`import torch` seguido de `import sklearn` derruba o Python** (access violation); sempre importar `sklearn` antes. Correção de raiz: ambiente com Python 3.11/3.12.
- O `streamlit` instalado **não abre** por conflito antigo com o `fastapi` 0.115 (não foi o docling). Importa quando chegar a interface.

## 9. O que o usuário quer discutir: REESTRUTURAÇÃO (perguntas abertas)

Ideias que o usuário levantou (ele pensa em reestruturar):
1. **Tornar o Supabase o banco oficial** (hoje é só espelho). Caminhos discutidos: **A** como está; **B** pipeline local publica e a **busca/interface leem do Supabase**; **C** migração completa (todas as etapas gravam direto no Supabase). O código tem **~59 pontos acoplados ao SQLite em 7 arquivos** (+27 em 2 geradores de notebook). A busca por palavras muda de BM25 para `ts_rank` do PostgreSQL ⇒ os resultados mudam e **teriam de ser medidos de novo**. Hoje existem **duas definições de esquema** (`db.py` e `sql/supabase_schema.sql`) a manter em sincronia. Recomendação feita: **B agora**, decidir C depois; declarar o esquema do Supabase como oficial.
2. **Supabase só como armazenamento** (PDFs e dados), com **todo o processamento no computador dele**. Desenho: PDFs no **Storage** (privado) + tabela `pdfs` com **estado** (`novo/lido/erro`) no lugar das pastas; Markdown/limpo são intermediários recriáveis (podem ficar só em cache local); programa de envio de PDFs; etapa 2 baixa o PDF antes de processar. Se mais de um computador processar, é preciso **reservar o trabalho** no banco (estado `processando`). Tamanho: 10 PDFs ≈ 40 MB ⇒ ⚠ 50 patentes ≈ 200 MB, 1000 ≈ 4 GB.
3. **Rodar em servidor para todos terem acesso ao código:** o Supabase **não hospeda código**; o lugar é o **GitHub** (a pasta já é repositório git). Que eu saiba, o Supabase **não oferece GPU** e suas funções têm limites que não comportam docling/BGE-M3 (❓ conferir). A RTX 3050 de 4 GB é modesta, mas ⚠ suficiente nesta escala (extrapolação: ~2,5 h para converter e ~2,5 h para vetorizar mil patentes, feito **uma vez** por patente; para perguntas só 1 vetor curto). GPU alugada só se o acervo chegar a milhares ou vários processarem ao mesmo tempo. A **etapa 8** (RPI semanal, leve, sem GPU) é candidata a rodar na nuvem (ex.: GitHub Actions; ❓ confirmar cota).
4. **Modelo A (Gemini) × B (BGE-M3):** usar o embedding do Gemini por API eliminaria a necessidade de GPU e de cada colega ter o modelo de 2 GB, mas custa por uso, depende da chave e exige **refazer todos os vetores** (tamanho diferente de 1.024; a tabela do Supabase hoje tem coluna fixa de 1.024). Decisão deve vir da avaliação.

Perguntas em aberto para o usuário decidir: o que "oficial" significa para o grupo (várias pessoas gravando? só a busca lendo? banco como entrega ao professor? interface online?); quantos PDFs são esperados no total; quem vai publicar; se o repositório vai para o GitHub; quando a lista-semente oficial, a chave do Gemini e o acesso à RPI chegam.

## 10. Pendências conhecidas (resumo)

Trocar a **senha do banco** · lista-semente oficial · chave do Gemini (etapa 6 e modelo A) · acesso à RPI (etapa 8) · mais PDFs (≥50) e **perguntas reais** · aplicar os ajustes ao `docs/avaliacao.md` · decidir sobre titular/inventor na busca · definir se/como a busca passa a ler do Supabase · colocar o código no GitHub (não feito; exige a conta e a decisão do usuário).

## 11. Erros que o assistente cometeu e corrigiu (para calibrar a confiança)

Métrica de reivindicações que dava 100% a tudo; limpeza que apagava texto legítimo e juntava palavras compostas; mapa 2D que sugeria o contrário do resultado real; cópia para o Supabase que não gravava; afirmação "decisão do grupo" sem saber. Todos corrigidos e registrados no `CLAUDE.md`. **Valide números importantes antes de decidir com base neles.**

## 12. Interface (front-end) e API do LLM — decisões novas e achados (16/11/2026)

- **Decisão nova do usuário:** o LLM de geração será a **API da OpenAI, não o Gemini** (os documentos do projeto ainda citam Gemini). A assinatura do ChatGPT **não** dá acesso à API (chave e cobrança separadas). ❓ Chave, orçamento e modelos a definir. O "modelo A" de embedding passa a ser candidato da OpenAI (vetor de **outro tamanho** que o 1024 atual ⇒ refazer vetores e usar outra coluna/tabela).
- **O front-end já existe** (✅ examinado): `frontend/encontra-prototipo`, React + Vite + TypeScript + Tailwind, design system "Encontra", com **dados fictícios**. Liga-se a um backend pela variável `VITE_API_URL`. O **contrato** (`docs/API.md` do front): `POST /ask` com **streaming SSE** (eventos `step`, `sources` antes do texto, `delta`, `done`, `error`); `GET/PATCH/DELETE /conversations`; `GET /patents/{número}`; backend previsto em Python (FastAPI), com CORS para `localhost:5173`.
- **Regras do contrato:** toda frase com fato tem `[n]` e todo `[n]` existe em `citations` e `sources`; cada fonte traz `excerpt` e `highlight`; nada encontrado ⇒ `empty: true` + 2 sugestões "Buscar <tema>"; filtros (`status`, `ipc`, `periodo`, `patente`) aplicados **na recuperação**, não depois; o servidor para de gerar se o cliente desconecta; `followUps` (2–3 sugestões).
- **Lacunas entre o front e o nosso banco (✅):** `status` com **8 valores** (depositado, publicado, em-exame, exigência, concedida, indeferida, arquivada, extinta) × **3** do plano (pedido/concedida/extinta); `history` da RPI e tabela de prazos (publicação + 90 dias) dependem da **etapa 8**; `laySummary`/`plainSummary` dependem da **etapa 6**; faltam no banco `inventores`, data de publicação e link do INPI; **não há** tabelas de conversas nem login; o histórico da sidebar é por usuário.
- **Cuidado de integridade:** "publicado" (código A2 do documento) é o status **na data da publicação**, não o atual. Mostrá-lo como status atual enganaria; sem a etapa 8, o front precisa de um estado "indisponível" (hoje não existe).
- **Arquitetura-alvo (proposta, ainda não implementada):** dois sistemas separados. **Pipeline de dados** (lote; seu computador ou Colab): PDFs → … → Supabase. **Aplicação online:** navegador (front hospedado) → **backend Python** (hospedado) que (1) vetoriza a pergunta, (2) faz a busca híbrida no Supabase (de preferência numa **função SQL**), (3) monta o prompt com os trechos e chama a OpenAI em streaming, (4) devolve eventos SSE. A chave da OpenAI fica **só no backend**. **Colab não serve o front** (sessão temporária, sem endereço fixo). Hospedagem (Vercel/Netlify para o front; Render/Cloud Run/etc. para o backend) ❓ não verificada; confirmar limites e preços.
- **Embedding em produção:** o BGE-M3 (~2 GB) provavelmente **não cabe** em hospedagens gratuitas pequenas (❓ a confirmar), e o Supabase não calcula vetores; um embedding por **API** evita GPU/RAM no servidor, ao custo de pagar por uso e refazer vetores. A qualidade em português **não foi medida**; a avaliação decide. Sugestão: o backend deve permitir trocar o provedor de embedding.
- **Auth e público:** o front prevê tela de login; o **Supabase Auth** pode cuidar disso e do histórico por usuário (RLS). Isso se liga à pergunta em aberto "público externo × interno".
- **Privacidade:** enviar texto de patentes à OpenAI é aceitável se forem documentos **já publicados**; confirmar com a InovaUFRJ que nenhuma patente ainda sigilosa entrará.
- **Ordem sugerida:** (1) GitHub + `README` + `requirements.txt`; (2) **backend mínimo FastAPI** cumprindo o contrato, usando a nossa busca e a OpenAI, com o front real em localhost (primeira demonstração ponta a ponta); (3) PDFs no Storage e migração do pipeline para gravar no Supabase; (4) etapas 6 e 8; (5) avaliação; (6) hospedagem.
