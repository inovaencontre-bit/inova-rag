import raw from './mock-patents.json';
import { addDays } from '../lib/format';
import type { AssistantResponse, Citation, DeadlineRow, Patent, PatentDetails, PatentStatus, Source } from '../types';

type RawPatent = (typeof raw.patents)[number];

const toDetails = (p: RawPatent): PatentDetails => ({
  number: p.number,
  title: p.title,
  laySummary: p.laySummary,
  status: p.status as PatentStatus,
  ipc: p.ipc[0],
  holder: p.holder,
  inventors: p.inventors,
  filedAt: p.filedAt,
  publishedAt: p.publishedAt,
  grantedAt: 'grantedAt' in p ? p.grantedAt : undefined,
  inpiUrl: p.inpiUrl,
  plainSummary: p.plainSummary,
  technicalSummary: p.technicalSummary,
  claims: p.claims,
  history: p.history,
});

const DETAILS = new Map(raw.patents.map((p) => [p.number, toDetails(p)]));
const RAW = new Map(raw.patents.map((p) => [p.number, p]));

export const getMockPatentDetails = (number: string) => DETAILS.get(number);

/** Só os campos de Patent (o que vai nos cartões). */
const toPatent = ({ plainSummary: _a, technicalSummary: _b, claims: _c, history: _d, ...p }: PatentDetails): Patent => p;

const patentsFor = (numbers: string[]) => numbers.map((n) => toPatent(DETAILS.get(n)!));

/** Fontes numeradas na ordem dada; o destaque vira [início, fim] dentro do trecho. */
function sourcesFor(numbers: string[]): Source[] {
  return numbers.map((number, i) => {
    const p = RAW.get(number)!;
    const start = p.excerpt.text.indexOf(p.excerpt.highlight);
    return {
      n: i + 1,
      patentNumber: p.number,
      title: p.title,
      section: p.excerpt.section,
      excerpt: p.excerpt.text,
      // indexOf = -1 se o trecho não existir: nesse caso não destaca nada.
      highlight: start < 0 ? [0, 0] : [start, start + p.excerpt.highlight.length],
      inpiUrl: p.inpiUrl,
    };
  });
}

const citationsOf = (sources: Source[]): Citation[] =>
  sources.map((s) => ({ n: s.n, patentNumber: s.patentNumber, section: s.section }));

/** Prazo de resposta a uma exigência: publicação na RPI + 90 dias. */
const RESPONSE_DAYS = 90;

function deadlineRows(numbers: string[]): DeadlineRow[] {
  return numbers.map((number, i) => {
    const p = DETAILS.get(number)!;
    const last = p.history[0]; // despacho mais recente = a exigência
    return {
      patentNumber: number,
      title: p.title,
      citation: i + 1,
      rpi: last.rpi ?? 0,
      publishedAt: last.date,
      deadline: addDays(last.date, RESPONSE_DAYS),
      status: p.status,
    };
  });
}

/** Tamanho fictício da base, mostrado em "Buscando trechos em N patentes…". */
export const PORTFOLIO_SIZE = 612;

const BIOFUEL = ['BR 10 2019 990341-7', 'BR 10 2020 990587-2', 'BR 10 2017 990233-0'];
const EXIGENCIAS = ['BR 10 2022 990418-5', 'BR 10 2021 990276-8', 'BR 10 2023 990154-1', 'BR 10 2020 990832-6'];

const biofuelSources = sourcesFor(BIOFUEL);
const exigenciaSources = sourcesFor(EXIGENCIAS);

/** Respostas prontas que o askAssistant() simulado devolve. */
export const MOCK_ANSWERS = {
  biofuel: {
    answer:
      'Encontrei **3 patentes** da UFRJ ligadas a biocombustíveis: duas concedidas e uma em exame [1][2][3]. ' +
      'A mais madura para licenciamento é a de biodiesel a partir de óleo de cozinha usado, concedida em 2024 [1].',
    citations: citationsOf(biofuelSources),
    sources: biofuelSources,
    patents: patentsFor(BIOFUEL),
    followUps: [
      'Compare as três patentes',
      'Quais têm reivindicações sobre o catalisador?',
      'Quem são os inventores?',
    ],
  },
  exigencias: {
    answer:
      '**4 pedidos** receberam exigência técnica (despacho 6.1) nas últimas 4 RPIs. ' +
      'O prazo de resposta é de 90 dias a partir da publicação; o mais urgente vence em **04/01/2027** [1].',
    citations: citationsOf(exigenciaSources),
    sources: exigenciaSources,
    patents: patentsFor(EXIGENCIAS),
    table: { kind: 'deadlines', rows: deadlineRows(EXIGENCIAS) },
    followUps: ['Quais desses são da área de saúde?', 'Mostre o histórico do mais urgente'],
  },
} satisfies Record<string, AssistantResponse>;

export type MockAnswerKey = keyof typeof MOCK_ANSWERS | 'noResult';

// Temas próximos sugeridos quando não há resultado (chave sem acento, minúscula).
const RELATED_TOPICS: Record<string, [string, string]> = {
  'fusao nuclear': ['física de plasmas', 'reatores'],
};
const DEFAULT_RELATED: [string, string] = ['biocombustíveis', 'exigências técnicas'];

const normalize = (s: string) => s.toLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu, '');

/** Resposta "sem resultado" (EmptyState na conversa), citando o tema da pergunta quando der. */
export function buildNoResult(question: string): AssistantResponse {
  const topic = question.match(/sobre (.+?)[?.!\s]*$/i)?.[1];
  const [a, b] = (topic && RELATED_TOPICS[normalize(topic)]) || DEFAULT_RELATED;
  return {
    answer:
      `Não encontrei patentes da UFRJ sobre ${topic ?? 'esse tema'} na base atual. ` +
      `Posso buscar temas próximos, como ${a} ou ${b}, ou você pode reformular a pergunta.`,
    citations: [],
    sources: [],
    patents: [],
    followUps: [`Buscar ${a}`, `Buscar ${b}`],
    empty: true,
  };
}

export const getMockAnswer = (key: MockAnswerKey, question: string): AssistantResponse =>
  key === 'noResult' ? buildNoResult(question) : MOCK_ANSWERS[key];
