# Encontra · protótipo (INOVA-RAG)

## Passo a passo (Windows)
1. Instale o Node.js (versão LTS) em https://nodejs.org
2. Instale o Claude Code seguindo https://docs.claude.com/en/docs/claude-code (ou, no terminal: `npm install -g @anthropic-ai/claude-code`).
3. Descompacte esta pasta (por exemplo em `C:\projetos\encontra-prototipo`) e abra no VS Code.
4. No terminal do VS Code, dentro da pasta, rode `claude` e entre com sua conta.
5. Cole as etapas de `docs/PROMPTS.md`, uma por vez. O Claude Code lê o `CLAUDE.md` sozinho.
6. Para ver o resultado: `npm run dev` e abra o endereço mostrado (normalmente http://localhost:5173).

## O que há aqui
- `CLAUDE.md`: contexto e regras que o Claude Code segue sempre
- `docs/design-system.pdf` e `.txt`: o design system "Encontra" (Rodada D)
- `docs/PROMPTS.md`: roteiro de etapas
- `src/styles/tokens.css`: tokens oficiais extraídos do PDF
- `src/mock/mock-patents.json`: patentes fictícias de exemplo
