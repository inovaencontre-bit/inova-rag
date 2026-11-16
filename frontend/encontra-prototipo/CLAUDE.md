# Encontra · protótipo de frontend (INOVA-RAG)

## Contexto
Projeto da disciplina de Inteligência Artificial (UFRJ, Grupo 4). O INOVA-RAG é um assistente de busca em patentes da UFRJ, com apoio da InovaUFRJ. O produto se chama **Encontra**. Usuário-alvo: analistas de transferência de tecnologia (ex.: "Ana Ribeiro"). Todo o texto da interface é em **português do Brasil**.

## Objetivo desta etapa
Construir **somente o frontend**, rodando em **localhost**, como protótipo clicável fiel ao design system. **Sem backend real**: use uma camada de dados mock (`src/mock/`) com patentes **fictícias**. A interface deve avisar isso com o selo "Exemplo ilustrativo · patentes fictícias".

## Fonte da verdade do visual
- `docs/design-system.pdf` (14 páginas; texto em `docs/design-system.txt`). Leia antes de codar.
- `src/styles/tokens.css` já contém os tokens oficiais (página 14). Use SEMPRE as variáveis CSS; **nunca escreva cor hexadecimal solta** nos componentes.
- A página 14 também traz o `tailwind.config.js`, a lista de componentes React com props e os tipos TypeScript (`PatentStatus`, `Patent`, `Source`, `Dispatch`). O texto extraído pode estar truncado: reconstrua o config a partir do PDF e dos tokens.

## Stack
Vite + React + TypeScript + Tailwind CSS 3 + `lucide-react` (strokeWidth 1.75) + fontes via `@fontsource/nunito-sans` e `@fontsource/ibm-plex-mono`. Sem Next.js, sem backend.

## Regras de design (do documento)
- Layout em 3 colunas: sidebar (280px) · conversa (máx. 760px) · painel de fontes (480px, aparece ao clicar numa citação).
- **Fonte oficial sempre à vista**: toda frase da resposta liga a um marcador de citação [n] que abre o painel de fontes, com o trecho em destaque (`highlight-source`) e o link "Abrir documento no INPI".
- **StatusBadge** sempre com ícone + texto + cor (nunca só cor). São 8 status: depositado, publicado, em-exame, exigência, concedida, indeferida, arquivada, extinta. Use os tokens `color-status-*`.
- Números de pedido (BR 10 …) e códigos IPC em fonte mono.
- Aviso fixo abaixo do campo de pergunta: "As respostas são geradas por IA a partir das patentes. Confira sempre a fonte."
- Acessibilidade: foco visível (`:focus-visible`), `aria-label` nos botões de ícone, `aria-live="polite"` na resposta em geração, respeitar `prefers-reduced-motion`, contraste AA.
- Dados que parecem reais mas são mock devem estar marcados como exemplo ilustrativo.

## Telas e estados a cobrir
1. Início (saudação "Olá, Ana. O que vamos encontrar hoje?", sugestões de perguntas, campo de pergunta).
2. Conversa com resposta, cards de patente e painel de fontes.
3. Resposta em tabela (ex.: exigências com prazo de resposta).
4. Ficha da patente (PatentSheet) com StatusTimeline dos despachos da RPI.
5. Estados: gerando (RetrievalSteps), sem resultado (EmptyState), erro de conexão (Toast), confirmação ao excluir conversa, login.

## Camada de dados (preparada para o backend futuro)
Todas as chamadas passam por `src/api/assistant.ts` com `askAssistant(question, filters) → { answer, citations, patents, followUps }`. Hoje devolve dados de `src/mock/` com atraso e "streaming" simulado. Mais tarde será trocada por um endpoint HTTP do back-end (RAG em Python), sem mexer nos componentes.

## Como trabalhar
- Faça por etapas pequenas (ver `docs/PROMPTS.md`); ao fim de cada etapa rode `npm run dev` e `npx tsc --noEmit`.
- Não invente cores, espaçamentos nem componentes fora do design system; se faltar algo, pergunte.
- Comente só o que não for óbvio. Nomes de componentes em inglês (como no documento), texto de interface em português.
