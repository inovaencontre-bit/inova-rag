# Continuar aqui — estado em 16/11/2026 (para a próxima sessão)

> Leia também o `CLAUDE.md` (decisões e lições) e o `README.md`. Este arquivo só diz **onde paramos** e **o que fazer agora**.
> Não contém senhas nem chaves. Nunca cole nenhuma no chat.

## Em uma frase

O pipeline e a busca funcionam e estão publicados no Supabase; estamos **preparando o código para o GitHub** e travamos no **login do `gh` com a conta do projeto**.

## Pronto (✅ verificado)

- Pipeline (registro → texto → limpeza → seções → trechos → índices) e busca (palavras, vetor BGE-M3, híbrida) com **10 patentes de teste**.
- **Supabase** com os dados publicados e verificados (10 patentes, 385 trechos, 385 vetores; RLS só leitura). Hoje é **espelho** do SQLite local.
- Repositório local preparado, **nada publicado**: `README.md`, `requirements.txt`, `requirements-leitura.txt`, `notebooks/limpar_saidas.py`, notebooks sem saídas (executados ficam em `notebooks/_com_saidas/`, ignorado), caminho fixo corrigido, varredura sem vazamentos.
- Git: **1 commit** (hash `02491ef`), com o **e-mail do projeto** no lugar do pessoal; **21 alterações ainda não commitadas**; **sem remoto**. A identidade local do repositório é a do projeto.

## Em andamento: login do `gh` na conta do projeto (GitHub: `inovaencontre-bit`)

- Hoje o `gh` só conhece a conta **`finAi04`** (que **não** é a do projeto). O login da conta do projeto **falhou várias vezes** (`request_failed`) e deixou **8 janelas do PowerShell com `gh auth login` presas**, cada uma com um código diferente. Isso confunde o processo.
- O navegador padrão do Windows agora é o **Opera**, que o usuário diz estar logado em `inovaencontre-bit`.

### Como fazer limpo (uma tentativa só)

1. **Fechar todas as janelas do PowerShell** com `gh` esperando (ou, em um PowerShell: `Get-Process gh | Stop-Process`).
2. Abrir **um** PowerShell novo e rodar **uma vez**:
   `gh auth login --hostname github.com --git-protocol https --web`
3. Copiar o código, apertar Enter, e no Opera (conferindo que o canto superior direito mostra `inovaencontre-bit`) abrir `github.com/login/device`, digitar o código, **Continue** e **Authorize**. O sucesso é uma tela dizendo que o dispositivo foi conectado.
4. Conferir: `gh auth status` (devem aparecer as duas contas). Se a ativa for `finAi04`: `gh auth switch --user inovaencontre-bit`.

**Se falhar de novo**, usar **token**: na conta do projeto, github.com/settings/tokens → *classic*, só a permissão `repo`, validade curta; no terminal `gh auth login` → GitHub.com → HTTPS → *Paste an authentication token*. O token é uma senha: **só no terminal, nunca no chat**. Se persistir, conferir em github.com/settings/emails se `inova.encontre@gmail.com` está **verificado** (conta criada em 16/11/2026, pode ter restrição de conta nova).

## Próximos passos, em ordem

1. Concluir o login (acima). **Só depois** que `gh api user --jq .login` mostrar `inovaencontre-bit`:
2. Organizar o trabalho em **commits separados** (mostrar a lista e **pedir aprovação**).
3. Criar o repositório **privado** em `inovaencontre-bit` e enviar (**só com "sim" explícito**; publica código num serviço externo).
4. Convidar os colegas (cada um pela própria conta).
5. **Notebooks do Colab só de leitura** em `colab/` (explorar, buscar), lendo do Supabase com chave só de leitura.
6. **Migrar para o Supabase como banco oficial** (pipeline grava direto, PDFs no Storage, esquema versionado em `sql/`, papéis separados, prova de equivalência com o SQLite, nova medição da busca).

## Pendências e decisões em aberto

- **Trocar a senha do banco** (Supabase → Reset database password; atualizar o `.env`) **antes de dar acesso a qualquer colega**. A atual foi exposta no chat.
- A pasta `docs/` tem 3 arquivos **do usuário** (avaliação em PDF/pptx): decidir se entram no repositório.
- O nome do autor do commit continua "Enrico": decidir se muda para o nome do projeto.
- **LLM de geração = API da OpenAI** (não Gemini): faltam chave, orçamento e modelos; atualizar `CLAUDE.md`, `docs/avaliacao.md` e o PDF para leigos, que ainda citam Gemini.
- Público externo × interno (login); status da patente (front espera 8 valores, o plano tinha 3); etapas 6 e 8; lista-semente oficial; mais PDFs e perguntas reais para a avaliação.
- O front-end (`frontend/encontra-prototipo`) **fica de fora por enquanto**; o contrato dele está em `frontend/encontra-prototipo/docs/API.md`.

## Regras para a sessão nova

- Quem pergunta é **estudante e leigo**: explicar passo a passo, com analogias.
- **Não pedir nem repetir senhas, tokens ou chaves.** O `.env` fica só local e nunca vai em `.zip`.
- **Não commitar, enviar nem criar repositório sem pedido explícito.**
- Não confiar na memória: conferir o estado real (`git status`, `gh auth status`, `git log`) antes de agir.
- Evitar muitas tentativas ao mesmo tempo no terminal (foi o que travou o login).
