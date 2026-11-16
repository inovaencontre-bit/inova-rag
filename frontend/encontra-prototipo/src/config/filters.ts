// Configuração da interface (não é dado do backend): rótulos e opções dos filtros e sugestões iniciais.
import type { FilterKind, FilterOption } from '../types';

export const FILTER_LABELS: Record<FilterKind, string> = {
  status: 'Status',
  ipc: 'Área (IPC)',
  periodo: 'Período',
  patente: 'Patente',
};

export const FILTER_OPTIONS: Record<FilterKind, FilterOption[]> = {
  status: [
    { value: 'depositado', label: 'Depositado', tagLabel: 'Status: Depositado' },
    { value: 'publicado', label: 'Publicado', tagLabel: 'Status: Publicado' },
    { value: 'em-exame', label: 'Em exame', tagLabel: 'Status: Em exame' },
    { value: 'exigencia', label: 'Exigência', tagLabel: 'Status: Exigência' },
    { value: 'concedida', label: 'Concedida', tagLabel: 'Status: Concedida' },
    { value: 'indeferida', label: 'Indeferida', tagLabel: 'Status: Indeferida' },
    { value: 'arquivada', label: 'Arquivada', tagLabel: 'Status: Arquivada' },
    { value: 'extinta', label: 'Extinta', tagLabel: 'Status: Extinta' },
  ],
  ipc: [
    { value: 'C10L', label: 'C10L · Combustíveis', tagLabel: 'Área: C10L' },
    { value: 'C12P', label: 'C12P · Fermentação', tagLabel: 'Área: C12P' },
    { value: 'B01J', label: 'B01J · Catálise', tagLabel: 'Área: B01J' },
    { value: 'A61K', label: 'A61K · Saúde', tagLabel: 'Área: A61K' },
  ],
  periodo: [
    { value: '4-semanas', label: 'Últimas 4 semanas', tagLabel: 'Período: últimas 4 semanas' },
    { value: '6-meses', label: 'Últimos 6 meses', tagLabel: 'Período: últimos 6 meses' },
    { value: '1-ano', label: 'Último ano', tagLabel: 'Período: último ano' },
  ],
  // Sem menu: só é criado por "Perguntar sobre esta patente".
  patente: [],
};

export const SUGGESTIONS = [
  'Quais patentes temos em biocombustíveis?',
  'Explique em linguagem simples uma patente pelo número',
  'Quais pedidos tiveram exigência técnica no último mês?',
  'Quais patentes concedidas em saúde estão disponíveis para licenciamento?',
];
