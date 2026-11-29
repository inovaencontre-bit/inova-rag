# Notebooks do Colab (somente leitura)

Servem para **olhar os dados** e **fazer perguntas** sem instalar nada no seu computador. Eles só leem o Supabase:
não alteram nada, então não há como estragar o banco.

| Notebook | Para quê |
|---|---|
| `1_explorar.ipynb` | Contagens, lista de patentes, uma patente por dentro, gráficos dos trechos, falhas |
| `2_buscar.ipynb` | Escrever uma pergunta e ver as patentes (palavras, significado ou híbrida), com **reranker** opcional e uma célula que **mede** se ele ajuda (use a GPU T4) |
| `4_perguntar.ipynb` | **O caminho completo**: pergunta → busca → reranker → **Claude** escreve a resposta citando `[n]` → conferência das citações. O prompt do Claude mora na seção 3. Usa a API do Claude (paga) só se você criar o segredo `ANTHROPIC_API_KEY`; sem ele usa um texto de teste. Também ajuda a calibrar o "nada encontrado" |
| `5_interface.ipynb` | **Experimento:** sobe o backend e a tela (Encontra) dentro do Colab e abre a interface. Usa `GITHUB_TOKEN` e `DATABASE_URL` (poder de escrita: cuidado) e, opcionalmente, `ANTHROPIC_API_KEY`. Sessão temporária |
| `3_pipeline.ipynb` | **Processar PDFs novos** (⚠️ este **grava** no banco; veja a seção abaixo) |

## Como usar (cada integrante, uma vez)

1. **Abrir no Colab.** Em [colab.research.google.com](https://colab.research.google.com): *Arquivo → Abrir notebook → GitHub*,
   entre com a sua conta do GitHub (a que foi convidada para o repositório) e escolha o repositório `inova-rag`, pasta `colab/`.
   **Marque "Incluir repositórios particulares"** nessa janela: sem isso o Colab só pede ao GitHub acesso aos públicos e o
   notebook dá "Notebook não encontrado / Not Found", mesmo depois de autorizar. Na janela do GitHub, autorize e, se
   aparecer `inovaencontre-bit` com o botão **Grant**, clique nele. A autorização usa janelas pop-up: se o navegador
   avisar "pop-up bloqueada", libere para `colab.research.google.com` e clique em "Tentar novamente".
2. **Criar os dois segredos.** Na barra da esquerda, ícone da **chave** (🔑 *Secrets*) → *Adicionar novo segredo*:
   `SUPABASE_URL` e `SUPABASE_ANON_KEY`. Ligue **"Acesso ao notebook"** em cada um. Os valores o responsável pelo banco passa
   pelo canal privado do grupo (não pelo GitHub). Em Supabase: *Project Settings → API*; a chave é a pública, `anon`/`publishable`.
3. **Executar tudo** (*Ambiente de execução → Executar tudo*). No `2_buscar`, escolher **GPU T4** (*Alterar tipo de ambiente*) deixa
   mais rápido, mas funciona sem.

## O que a chave "anon" pode e não pode

Pode **ler** as tabelas e chamar as funções de busca. **Não pode** inserir, alterar, apagar nem esvaziar (o esquema retira esses
privilégios e o RLS só tem política de leitura). Por isso ela pode circular no grupo; mesmo assim, não a publique em lugar aberto.
**Nunca** use nos notebooks `1` e `2` a senha do banco, o `DATABASE_URL` nem a Secret key: esses dão escrita.
Só o `3_pipeline` os usa, e de propósito.

## Processar PDFs novos (`3_pipeline.ipynb`)

1. **Soltar o PDF.** No site do Supabase: *Storage → pdfs → nao_lido* → arrastar os PDFs.
2. **Abrir o `3_pipeline` no Colab** e criar **4 segredos** (instruções dentro do notebook): `GITHUB_TOKEN`
   (token só de leitura, fine-grained, só este repositório), `SUPABASE_URL`, `SUPABASE_SECRET_KEY` e `DATABASE_URL`.
3. **Executar tudo.** Ele baixa, registra (recusa duplicado), converte, separa, gera vetores e grava no banco. O PDF vai para
   `lido/` ou `erro/<tipo>/`. As falhas ficam na tabela `falhas` para revisão manual.

**Só uma pessoa por vez.** Gravar patentes diferentes ao mesmo tempo não dá conflito, mas duas pessoas pegando o **mesmo** PDF
trabalham à toa. **Este notebook usa chaves de escrita:** o `GITHUB_TOKEN` não precisa (nem deve) ter escrita, e nenhuma chave
vai para o notebook, para prints ou para mensagens. Se a sessão cair no meio, rode de novo: o passo 8 completa o que ficou
registrado e sem vetores.

## Preciso das funções de busca no banco

O `2_buscar` chama `buscar_palavras` e `buscar_vetor`, criadas por [`../sql/leitura_funcoes.sql`](../sql/leitura_funcoes.sql)
(Supabase → *SQL Editor* → colar → *Run*; pode rodar de novo sem problema). Só uma pessoa precisa fazer isso, uma vez.

## Limitações

- O Colab **não atualiza sozinho** ao mudar o repositório: reabra o notebook (ou o arquivo) para pegar a versão nova.
- A sessão do Colab é temporária: o modelo (~2 GB) é baixado de novo a cada sessão do `2_buscar`.
- Editar o gerador `gerar_colab.py` e rodar `python colab/gerar_colab.py`; **não** edite o `.ipynb` direto (é sobrescrito).
- É busca de **descoberta** (top-k): não responde "quantas patentes..." nem devolve listas completas.
