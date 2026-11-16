// Tipos principais do design system (página 14).
export type PatentStatus =
  | 'depositado' | 'publicado' | 'em-exame' | 'exigencia'
  | 'concedida' | 'indeferida' | 'arquivada' | 'extinta';

export type Patent = {
  number: string; title: string; laySummary: string; status: PatentStatus;
  ipc: string; holder: string; inventors: string[];
  filedAt: string; publishedAt?: string; grantedAt?: string; inpiUrl: string;
};

export type Source = {
  n: number; patentNumber: string; title: string; section: string;
  excerpt: string; highlight: [number, number]; inpiUrl: string;
};

export type Dispatch = { date: string; rpi?: number; code?: string; description: string };

/** Marcador [n] da resposta → fonte n. */
export type Citation = { n: number; patentNumber: string; section: string };

/** Dados completos da ficha (PatentSheet). */
export type PatentDetails = Patent & {
  plainSummary: string;
  technicalSummary: string;
  claims: string[];
  history: Dispatch[];
};

/** Linha da tabela de exigências com prazo de resposta. Datas em ISO (aaaa-mm-dd). */
export type DeadlineRow = {
  patentNumber: string;
  title: string;
  citation: number;
  rpi: number;
  publishedAt: string;
  deadline: string;
  status: PatentStatus;
};

/** Resposta completa de askAssistant(). É o contrato com o backend (RAG em Python). */
export type AssistantResponse = {
  answer: string; // markdown com marcadores [n]
  citations: Citation[];
  sources: Source[];
  patents: Patent[];
  /** Resposta em tabela (ex.: exigências com prazo). */
  table?: { kind: 'deadlines'; rows: DeadlineRow[] };
  /** Nada encontrado: a interface mostra o EmptyState e as sugestões viram buscas diretas. */
  empty?: boolean;
  followUps: string[];
};

// Filtros do Composer. 'patente' vem de "Perguntar sobre esta patente".
export type FilterKind = 'status' | 'ipc' | 'periodo' | 'patente';

export type FilterOption = {
  value: string;
  /** Texto no menu de opções. */
  label: string;
  /** Texto na etiqueta de filtro ativo (ex.: "Status: Exigência"). */
  tagLabel: string;
};

export type ActiveFilter = { kind: FilterKind; value: string; tagLabel: string };
