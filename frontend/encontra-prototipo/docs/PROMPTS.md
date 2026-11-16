# Prompts para colar no Claude Code, etapa por etapa

Antes de tudo, abra o terminal NA PASTA do projeto e rode `claude`. Depois cole uma etapa por vez e teste no navegador antes de seguir.

## Etapa 0 · leitura
Leia o CLAUDE.md, docs/design-system.txt e as páginas do docs/design-system.pdf. Resuma em 10 linhas o que vai construir e quais telas existem. Não escreva código ainda.

## Etapa 1 · base do projeto
Crie o projeto Vite + React + TypeScript + Tailwind 3 nesta pasta, instale lucide-react e as fontes @fontsource. Configure o Tailwind lendo os tokens de src/styles/tokens.css (reconstrua o tailwind.config.js a partir da página 14 do PDF). Monte o AppShell com Sidebar (logo "encontra", botão Nova conversa, busca no histórico, grupos Hoje/Ontem/Últimos 7 dias/Mais antigas, usuário Ana Ribeiro com selo "por InovaUFRJ") e uma área central vazia. Rode npm run dev e confirme que abre sem erro.

## Etapa 2 · tela inicial
Implemente a tela de início: saudação "Olá, Ana. O que vamos encontrar hoje?", 3 sugestões de pergunta clicáveis, Composer (campo de pergunta, ActiveFilterTag, FilterChip de Status, Área IPC e Período, botão enviar) e o aviso fixo de IA. Siga exatamente os estados default/focus/disabled do documento.

## Etapa 3 · conversa
Implemente UserMessage (balão à direita), AssistantAnswer (sem balão, com marcadores de citação [n]), StatusBadge (8 status, ícone + texto), PatentCard, SourcesPanel e SourceItem (trecho com destaque, seção da patente, link "Abrir documento no INPI"). Ao clicar numa citação, o painel de fontes abre à direita e rola até o item. Use src/mock/mock-patents.json.

## Etapa 4 · camada de dados e geração
Crie src/api/assistant.ts com askAssistant() usando os mocks, com atraso e texto chegando aos poucos. Mostre RetrievalSteps durante a geração (entendendo a pergunta, buscando trechos, escrevendo com citações) e o botão Parar. Deixe os tipos prontos para trocar por um endpoint real depois.

## Etapa 5 · ficha e tabela
Implemente PatentSheet (painel de 480px com abas) com StatusTimeline dos despachos da RPI, e a resposta em tabela densa (DataTable) para exigências com prazo de resposta. Conecte "Ver ficha" do PatentCard.

## Etapa 6 · estados e acabamento
Implemente EmptyState ("Não encontrei patentes sobre…"), Toast de erro de conexão com "Tentar de novo", ConfirmDialog para excluir conversa, menu da ConversationItem (Renomear/Excluir) e a tela de login. Revise acessibilidade: foco visível, aria-labels, aria-live, reduced motion. Compare cada tela com o PDF e liste diferenças.

## Etapa 7 · pronto para o back-end
Documente em docs/API.md o contrato esperado de POST /ask (entrada: pergunta e filtros; saída: resposta com citações, patentes e sugestões) para o grupo implementar com o pipeline RAG. Garanta que trocar o mock pelo fetch real mude só src/api/assistant.ts.
