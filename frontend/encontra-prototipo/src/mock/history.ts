import type { ActiveFilter } from '../types';
import type { MockAnswerKey } from './index';

/** Histórico inicial da sidebar (tela 1 do design system). daysAgo vira updatedAt na hora de carregar. */
export const INITIAL_HISTORY: { id: string; title: string; daysAgo: number }[] = [
  { id: '1', title: 'Patentes em biocombustíveis', daysAgo: 0 },
  { id: '2', title: 'Exigências técnicas recentes', daysAgo: 0 },
  { id: '3', title: 'Explicação BR 10 2021 990112-3', daysAgo: 1 },
  { id: '4', title: 'Tecnologias em saúde para licenciar', daysAgo: 3 },
  { id: '5', title: 'Anuidades a vencer em dezembro', daysAgo: 5 },
  { id: '6', title: 'Portfólio de química verde', daysAgo: 20 },
];

/** Conteúdo das conversas salvas: pergunta, qual resposta pronta usar e filtros ativos. */
export const SAVED_CONVERSATIONS: Record<string, { question: string; answer: MockAnswerKey; filters?: ActiveFilter[] }> = {
  '1': { question: 'Quais patentes da UFRJ temos em biocombustíveis?', answer: 'biofuel' },
  '2': {
    question: 'Quais pedidos tiveram exigência técnica nas últimas 4 semanas?',
    answer: 'exigencias',
    filters: [
      { kind: 'status', value: 'exigencia', tagLabel: 'Status: Exigência' },
      { kind: 'periodo', value: '4-semanas', tagLabel: 'Período: últimas 4 semanas' },
    ],
  },
  // As demais não têm patentes na base de exemplo: caem no estado "sem resultado".
  '3': { question: 'Explique em linguagem simples a patente BR 10 2021 990112-3', answer: 'noResult' },
  '4': { question: 'Quais patentes concedidas em saúde estão disponíveis para licenciamento?', answer: 'noResult' },
  '5': { question: 'Quais anuidades vencem em dezembro?', answer: 'noResult' },
  '6': { question: 'Quais patentes temos sobre química verde?', answer: 'noResult' },
};
