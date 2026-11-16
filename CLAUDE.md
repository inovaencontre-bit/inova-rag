# INOVA-RAG — Pipeline de dados (Fase 1)

Assistente RAG em português para encontrar e explicar patentes da UFRJ (apoio: InovaUFRJ). Grupo 4, disciplina de IA (EEI005, UFRJ). LLM: Gemini (API fornecida pelo grupo). Interface do protótipo: design system "Encontra" (frontend em localhost, depois).

Este arquivo descreve **só o processamento de dados** (inputs → banco → índices). Modelagem (embedding/busca/reranker), LLM e interface vêm depois.

## Escopo e decisões já tomadas
- Fase 1 = busca externa/de descoberta. Consultas de auditoria (contagens, listas exaustivas) ficam para a fase 2, porque top-k de RAG não garante completude.
- Corpus = "lista-semente" da InovaUFRJ (define quais patentes entram).
- PDFs têm **texto de verdade** (sem OCR). OCR é só contingência para PDFs escaneados que apareçam depois.
- Banco = **SQLite** (`db/inova.sqlite`), busca híbrida: BM25 (FTS5) + vetor (sqlite-vec ou similar).
- **Status da patente (concedida/pedido/extinta) vem exclusivamente da RPI (boletim semanal do INPI)**, nunca de texto gerado por LLM.
- Resumo em linguagem simples gerado pelo Gemini, 1x por patente, sem inventar e sem opinar sobre alcance jurídico.
- Embedding: comparar (A) Gemini via API (modelo a confirmar na API do grupo) e (B) BGE-M3 local; escolha decidida no conjunto de avaliação. Guardar sempre o nome do modelo junto do vetor.
- Tamanho/sobreposição de chunks são **hipóteses a testar**, não valores finais.

## Fonte dos PDFs (começar com pasta local; Drive é opcional)
O banco é o SQLite local. Os PDFs são só **entrada**, organizados em 3 pastas (caixa de entrada):
- `data/pdf_nao_lido/` — **entrada**: o PDF novo é solto aqui.
- `data/pdf_lido/` — PDFs já registrados na lista-semente. **É daqui que o resto do pipeline lê.**
- `data/pdf_erro/<tipo>/` — PDFs com problema, uma subpasta por tipo: `pdf_ilegivel`, `pdf_sem_texto` (provável escaneado → OCR), `sem_numero_pedido`, `sem_titulo`, `sem_data_deposito`, `sem_titulares`, `nome_diverge`, `nome_conflito`, `ja_registrado`. Com vários erros, vale o primeiro da lista (o mais grave); todos ficam em `logs/erros_pdf.csv`.

Fluxo atual: `python src/gerar_lista_semente.py` lê `pdf_nao_lido/`, **acrescenta** as patentes novas ao fim de `lista_semente.csv` (nunca reescreve a lista) e move o PDF para `pdf_lido/` ou `pdf_erro/`. **O registro é a própria lista:** cada linha guarda o `sha256` (impressão digital do conteúdo) e `data_registro` do PDF. "Já registrado" = mesmo `sha256` (arquivo igual, mesmo renomeado) **ou** mesmo número de pedido. Nunca se criam cópias `_dup`. Se a lista sumir mas houver PDFs em `pdf_lido/`, o script **para** em vez de duplicar. O notebook confere se registros = PDFs guardados. Provisório: a lista oficial da InovaUFRJ substitui o CSV quando chegar; depois a `s01` passa a gravar no SQLite.
- **Fase inicial (agora):** pasta local. ~10 PDFs de patentes já estão em `data/pdf_lido/`; construir/testar as etapas 2 a 5. Nenhuma integração necessária.
- **Quando o grupo precisar compartilhar os PDFs** (5 integrantes, ou se a InovaUFRJ entregar por lá): usar o Google Drive só para troca de arquivos. Opção mais simples: **Google Drive para computador em modo "espelhar arquivos"** (a pasta aparece como pasta local, sem código de API). Evitar modo "streaming" (arquivos ficam só na nuvem e quebram leitura em lote). Cada integrante copia para o seu `data/pdf_nao_lido/`.
- **Se for automatizar depois:** script `sync_pdfs` (`rclone sync` ou API do Drive com OAuth) copiando Drive → `data/pdf_nao_lido/`. Só criar quando houver necessidade.
- Se o corpus crescer ou o sistema for para um servidor: considerar bucket (Google Cloud Storage/S3). DVC/Git LFS só se quiserem versionar os PDFs.
- Regra: **todo o resto do pipeline lê só de `data/pdf_lido/`**, então trocar a fonte depois não mexe em nada.
- Nome do arquivo não é chave confiável: a chave é o **número do pedido normalizado** (sem espaços/pontuação, ex.: `BR1020200130811`), extraído **do próprio PDF** (campo `(21)`, sem usar o nome do arquivo como reserva). Se o nome divergir do número lido, o PDF vai para `pdf_erro/nome_diverge/`.
- Não versionar PDFs no git (`data/` no `.gitignore`).

## Estrutura do repositório
```
inova-rag/
  CLAUDE.md
  config.yaml            # caminhos, modelo de embedding, tamanhos de chunk
  lista_semente.csv      # lista provisória, gerada da capa dos PDFs
  data/pdf_nao_lido/  data/pdf_lido/  data/pdf_erro/<tipo>/  data/md/    # fora do git
  db/inova.sqlite        # fora do git
  notebooks/
    painel_inova.ipynb   # painel: registrar PDFs, funil, erros, panorama
  src/
    gerar_lista_semente.py  # PDFs novos -> lista_semente.csv (provisório, até a s01)
    sync_pdfs.py         # opcional, só depois: Drive -> data/pdf_nao_lido
    s01_metadados.py
    s02_pdf_to_md.py
    s03_limpeza.py
    s04_secoes.py
    s05_chunks.py
    s06_resumos.py
    s07_indices.py
    s08_status_rpi.py
    s09_verificacao.py
  tests/                 # amostra de ~10 patentes com resultado esperado
  logs/
```
Regras gerais: cada script é **idempotente** (rodar de novo não duplica), independente, aceita `--pedido X` para processar uma só, e registra falhas em `logs/`.

## Esquema do banco (rascunho)
- `patentes(pedido PK, titulo, data_deposito, data_concessao, titulares, ipc, link, pdf_path, md_path, em_lista_semente)`
- `secoes(id, pedido FK, tipo[resumo|descritivo|reivindicacoes], texto)`
- `reivindicacoes(id, pedido FK, numero, texto, independente BOOL)`  — independente = não cita outra reivindicação **ou** abre uma categoria nova (regra "b", decidida em 16/11/2026: ex. "Método … com o sistema da reivindicação 1", "Uso dos compostos das reivindicações 1 e 2"); categoria = 1ª palavra significativa da reivindicação. Limitação: sinônimos ("processo" × "método") contam como categorias diferentes
- `chunks(id, pedido FK, secao, reivindicacao_numero NULL, ordem, texto, cabecalho)`  — cabeçalho = número + título + seção
- `embeddings(chunk_id FK, modelo, vetor)`  — chave (chunk_id, modelo) permite comparar A e B
- `chunks_fts` (FTS5 sobre `chunks.texto`)
- `resumos(pedido FK, texto, modelo, versao_prompt, data)`
- `historico_status(pedido FK, rpi_numero, rpi_data, codigo_despacho, descricao)`
- `status_atual` (view): último despacho convertido por tabela `despacho_categoria(codigo, categoria[pedido|concedida|extinta])`
- `falhas(pedido, etapa, erro, data)` → fila de revisão manual

## As 9 etapas
1. **Metadados** — lista-semente InovaUFRJ + dados INPI → `patentes`.
2. **PDF → Markdown** — `pymupdf4llm` (comparar com `docling`/`marker` em 10 PDFs variados: antigos/recentes, curtos/longos). Grava `data/md/<pedido>.md`; falhas no log.
3. **Limpeza** — remover linhas repetidas em quase todas as páginas (cabeçalho/rodapé), juntar palavras hifenizadas, normalizar espaços e acentos. Atenção: layout em duas colunas pode embaralhar ordem; tabelas e fórmulas químicas podem sair ruins.
4. **Seções** — regras por título típico ("RESUMO", "REIVINDICAÇÕES", descritivo; **confirmar os títulos reais nos PDFs**). Dividir reivindicações pela numeração; marcar independentes. Falha da regra → `falhas` (revisão manual). Desenhos (imagens) são ignorados por ora.
5. **Chunks** — cada reivindicação = 1 chunk; descritivo em trechos de algumas centenas de palavras, respeitando parágrafos, com pequena sobreposição; prefixar cabeçalho.
6. **Resumo simples** — Gemini a partir do resumo + 1ª reivindicação; guardar versão do prompt e do modelo; InovaUFRJ revisa amostra.
7. **Índices** — embeddings em lote (modelo A e/ou B) + FTS5.
8. **Status (RPI)** — job semanal: baixar RPI, extrair despachos das patentes da lista, acrescentar em `historico_status`. Tabela de conversão de códigos validada com a InovaUFRJ.
9. **Verificação** — relatório de funil: lista → PDF → MD → seções → chunks → vetor (onde cai?). Revisão manual de 5–10 patentes a cada mudança de regra.

Dependências: 1→2→3→4→5 sequenciais; 6, 7 e 8 só precisam de 1 e 5.

## Ordem sugerida de implementação
1. 10 PDFs copiados à mão (já em `data/pdf_lido/`, registrados em `lista_semente.csv`) + `s01` gravando essas patentes no SQLite (`sync_pdfs` fica para depois).
2. `s02`–`s04` nas 10; tabela comparando conversores e % de seções detectadas (primeiro resultado para mostrar ao professor).
3. `s05`, `s07` (FTS5 primeiro, vetor depois) e uma busca de linha de comando.
4. `s09` + conjunto de avaliação (perguntas reais com patente esperada).
5. `s06`, `s08`.
6. Escalar para a lista-semente inteira.

## Em aberto
- Escopo final, forma de avaliação e público (externo vs interno) — definir com o professor.
- Modelo de embedding do Gemini disponível na API do grupo.
- Formato exato da lista-semente e acesso à RPI/INPI (download manual vs automático).
- Títulos de seção reais nos PDFs da UFRJ (**resolvido para as 10 de teste**; ver etapa 4 abaixo — reconferir ao escalar). **Primeiros achados (10 PDFs, `pymupdf4llm`):** `RESUMO` e `REIVINDICAÇÕES` aparecem como título próprio nas 10, mas com formatos diferentes no Markdown (`# <u>REIVINDICAÇÕES</u>`, `# **REIVINDICAÇÕES**`, com crase), então é preciso normalizar a linha antes de comparar. Os títulos do descritivo **variam** (`ESTADO DA TÉCNICA`, `CAMPO DE INVENÇÃO`, `BREVE DESCRIÇÃO DAS FIGURAS`, `DESCRIÇÃO DETALHADA DA INVENÇÃO`...), então o descritivo deve ser "tudo entre o resumo e as reivindicações", não uma lista de títulos. Problemas já vistos para as etapas 3 e 4: rodapé `Petição ... pág. x/y` dentro do texto; legendas de figura como `<!-- Start of picture text -->`; reivindicação colada no fim do parágrafo anterior (`BR1020240232151`, cl. 3); fórmulas viram "picture text" (`BR1020240274890`).
- Etapa 2 (`src/s02_pdf_to_md.py`): comparados `pymupdf4llm` (atualizou `pymupdf` para 2.1; importar como `pymupdf`, não `fitz`) e `docling` (OCR desligado, usa a GPU); `marker` não foi testado. Resultado nas 10 patentes: ambos têm título de resumo/reivindicações e recuperam **todas** as reivindicações, desde que a numeração seja procurada **dentro do texto** (1, depois 2, depois 3...) e não por quebra de linha, que ambos colam ou separam de forma inconsistente (a etapa 4 deve usar esse método). Diferença está no ruído: `docling` deixou 0 rodapés `Petição ... pág.`, 0 `<br>` e 0 "picture text" (só 127 marcas `<!-- image -->`, fáceis de remover); `pymupdf4llm` deixou 293 rodapés, 350 `<br>` e ~7.900 caracteres dentro de blocos "picture text" (**atenção: esse conteúdo NÃO é só lixo**, pode ter texto legítimo, ex.: o início da reivindicação 6 de `BR1020230180752`). `docling` é ~34% mais lento (9,1 s vs 6,8 s por patente, média) e puxa dependências pesadas (PyTorch). Conclusão provisória: **docling dá o texto bruto mais limpo**, mas veja a etapa 3: depois da limpeza a diferença quase some. Confirmar com mais patentes e conferência manual antes de decidir.
- Etapa 3 (`src/s03_limpeza.py`): lê `data/md/<conversor>/`, grava `data/md_limpo/<conversor>/` (original intacto) e métricas em `data/md_limpo/metricas_s03.csv`. **Regra de ouro: limpar não pode perder reivindicação**; o script compara a contagem antes/depois e recusa gravar se cair (isso pegou um defeito real na 1ª versão). Lições: (1) manter o conteúdo de "picture text", remover só as marcas; (2) hífen de fim de linha em português costuma ser **real** (`pode-se`, `pré-tratamento`): por padrão mantém o hífen e só cola sem hífen se a palavra colada já existe no documento; (3) `U+FFFD` entre palavras é um separador que o conversor não soube representar → vira espaço; (4) `<!-- formula-not-decoded -->` (docling) = fórmula que **faltou** no texto; é removida mas contada por patente (11 nas 10 patentes), para revisão na etapa 4. Resultado nas 10 patentes: 118 reivindicações antes e depois nos dois conversores, nenhuma palavra legítima perdida, nenhuma marca `<!--` restante; após a limpeza `docling` = 429.888 e `pymupdf4llm` = 435.272 caracteres (diferença de 1,2%). Padrão do script: `docling`.
- Banco: `src/db.py` cria `db/inova.sqlite` aos poucos (por enquanto `patentes`, `secoes`, `reivindicacoes`, `falhas`) e `sincronizar_patentes()` carrega a lista-semente em `patentes` (parte mínima da etapa 1; não apaga `data_concessao`/`link`).
- Etapa 4 (`src/s04_secoes.py`): lê `data/md_limpo/<conversor>/` e grava no banco; refazer substitui as linhas da patente (idempotente). Estrutura confirmada nas 10: capa → descritivo → REIVINDICAÇÕES → legendas dos desenhos → RESUMO. Regras: reivindicações vão do título até a 1ª legenda de figura em linha própria (`FIG. 1`, `FIGURAS`) ou até `RESUMO`, numeração procurada **dentro do texto**; resumo = texto após o **último** título `RESUMO` (senão, campo (57) da capa, com aviso); descritivo começa depois do **último campo da capa** no formato do INPI (`(NN) Rótulo:`), porque a ordem dos campos varia entre PDFs e números de peça como `suporte (21)` aparecem no texto. Vão para `falhas`: sem título de reivindicações, nenhuma reivindicação, menos reivindicações que marcadores "caracterizado", reivindicação > 8.000 caracteres, nenhuma independente, sem resumo, descritivo < 500 caracteres, capa não encontrada. Resultado: 10/10 patentes sem falha, 118 reivindicações (20 independentes); mesma contagem com o texto do `pymupdf4llm` (regras não dependem do conversor). Imperfeições conhecidas e aceitas: resumo de `BR1020200130811` começa com "UM VEÍCULO" (resto do título no próprio texto); última reivindicação de `BR1020230180752` termina com "(a) (b)" (restos de legenda).
- Etapa 5 (`src/s05_chunks.py`): lê `secoes`/`reivindicacoes` do banco e grava a tabela `chunks` (com `n_palavras` e `parametros`, ex. `p300_s50`, além das colunas do esquema). Resumo = 1 trecho; cada reivindicação = 1 trecho (cabeçalho diz se é independente); descritivo = trechos de até `--palavras` (padrão 300) **contando** a sobreposição, que é de até `--sobreposicao` (padrão 50) palavras em **frases inteiras**; subtítulo do descritivo (`ESTADO DA TÉCNICA`...) entra no cabeçalho e inicia trecho novo **sem** sobreposição; parágrafo longo é quebrado por frase (tabela por linha); trecho ainda pequeno (< 80 palavras) é completado com frases do parágrafo seguinte. Texto guardado **sem** o cabeçalho (a etapa 7 junta). Resultado nas 10: 385 trechos (10 resumos, 118 reivindicações, 257 do descritivo); descritivo com mediana 261 e máximo 300 palavras; nenhuma frase do descritivo perdida; sobreposição mediana 36 palavras (0 quando a última frase sozinha passa de 50). Valores 300/50 são hipóteses para a etapa 9.
- Painel: `notebooks/painel_inova.ipynb` é **gerado** por `notebooks/gerar_painel.py` (rodar `python notebooks/gerar_painel.py` e depois executar o notebook). Editar o gerador, não o `.ipynb`: regenerar sobrescreve mudanças feitas direto no notebook. Métricas em `data/md/metricas_s02.csv`; `--recalcular` refaz as métricas sem reconverter.
