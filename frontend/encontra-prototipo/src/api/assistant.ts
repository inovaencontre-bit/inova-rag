/**
 * Camada de dados do Encontra. É o ÚNICO arquivo que conhece o backend ou os mocks.
 * Os componentes importam só as funções e tipos daqui.
 *
 * - Sem VITE_API_URL: usa os mocks de src/mock/ (atraso e streaming simulados).
 * - Com VITE_API_URL: fala HTTP com o backend (RAG em Python) no contrato de docs/API.md.
 */
import { PORTFOLIO_SIZE, getMockAnswer, getMockPatentDetails, type MockAnswerKey } from '../mock';
import { INITIAL_HISTORY, SAVED_CONVERSATIONS } from '../mock/history';
import type { ActiveFilter, AssistantResponse, Citation, PatentDetails, Source } from '../types';

// VITE_API_URL=same-origin: o próprio backend serve esta página (ex.: no Colab), então a API está no mesmo endereço.
const RAW_API_URL = import.meta.env.VITE_API_URL;
const API_URL = RAW_API_URL === 'same-origin' ? window.location.origin : RAW_API_URL?.replace(/\/$/, '');

/** true = dados fictícios (sem backend). Com backend real, o selo "patentes fictícias" não se aplica. */
export const USING_MOCK = !API_URL;

// ── Tipos do contrato ────────────────────────────────────────────────────────

export type RetrievalStep = 1 | 2 | 3;

/** Eventos emitidos durante a geração, na ordem em que chegam. */
export type AssistantEvent =
  | { type: 'step'; step: RetrievalStep; patentCount: number }
  // As fontes chegam antes do texto, para os marcadores [n] já nascerem clicáveis.
  | { type: 'sources'; citations: Citation[]; sources: Source[] }
  | { type: 'delta'; text: string };

export type AskOptions = {
  /** Id da conversa (gerado no cliente). O backend usa para guardar o histórico e dar contexto. */
  conversationId: string;
  signal?: AbortSignal;
  onEvent?: (e: AssistantEvent) => void;
};

export type ConversationSummary = { id: string; title: string; updatedAt: string };

export type SavedConversation = {
  turns: { question: string; response: AssistantResponse }[];
  filters: ActiveFilter[];
};

type Opts = { signal?: AbortSignal };

/** Sem rede, servidor fora do ar ou resposta inválida. A interface mostra "Tentar de novo". */
export class ConnectionError extends Error {
  constructor(readonly status?: number) {
    super(status ? `O servidor respondeu ${status}` : 'Não foi possível conectar ao assistente');
    this.name = 'ConnectionError';
  }
}

export const isAbortError = (err: unknown) => err instanceof DOMException && err.name === 'AbortError';

// ── Funções públicas ─────────────────────────────────────────────────────────

/** POST /ask. Rejeita com AbortError ao clicar em "Parar" e com ConnectionError se falhar. */
export function askAssistant(question: string, filters: ActiveFilter[], opts: AskOptions): Promise<AssistantResponse> {
  return API_URL ? httpAsk(question, filters, opts) : mockAsk(question, filters, opts);
}

/** GET /conversations: histórico da sidebar. */
export function listConversations(opts: Opts = {}): Promise<ConversationSummary[]> {
  if (API_URL) return httpJson('/conversations', opts);
  const now = Date.now();
  return mockDelay(300, opts.signal, () =>
    INITIAL_HISTORY.map(({ id, title, daysAgo }) => ({
      id, title, updatedAt: new Date(now - daysAgo * 86_400_000).toISOString(),
    })));
}

/** GET /conversations/{id}: uma conversa antiga com perguntas, respostas e filtros. */
export function getConversation(id: string, opts: Opts = {}): Promise<SavedConversation> {
  if (API_URL) return httpJson(`/conversations/${encodeURIComponent(id)}`, opts);
  return mockDelay(500, opts.signal, () => {
    const saved = SAVED_CONVERSATIONS[id];
    if (!saved) return { turns: [], filters: [] };
    return {
      turns: [{ question: saved.question, response: getMockAnswer(saved.answer, saved.question) }],
      filters: saved.filters ?? [],
    };
  });
}

/** PATCH /conversations/{id}: renomear. */
export function renameConversation(id: string, title: string, opts: Opts = {}): Promise<void> {
  if (API_URL) return httpJson(`/conversations/${encodeURIComponent(id)}`, { ...opts, method: 'PATCH', body: { title } });
  return mockDelay(200, opts.signal, () => undefined);
}

/** DELETE /conversations/{id}: excluir. */
export function deleteConversation(id: string, opts: Opts = {}): Promise<void> {
  if (API_URL) return httpJson(`/conversations/${encodeURIComponent(id)}`, { ...opts, method: 'DELETE' });
  return mockDelay(200, opts.signal, () => undefined);
}

/** GET /patents/{número}: dados da ficha (PatentSheet). */
export function getPatentDetails(number: string, opts: Opts = {}): Promise<PatentDetails> {
  if (API_URL) return httpJson(`/patents/${encodeURIComponent(number)}`, opts);
  return mockDelay(400, opts.signal, () => {
    const details = getMockPatentDetails(number);
    if (!details) throw new Error(`Patente ${number} não encontrada`);
    return details;
  });
}

// ── Implementação HTTP ───────────────────────────────────────────────────────

/** Só kind e value vão para o backend; tagLabel é texto de interface. */
const wireFilters = (filters: ActiveFilter[]) => filters.map(({ kind, value }) => ({ kind, value }));

async function httpJson<T>(path: string, { signal, method = 'GET', body }: Opts & { method?: string; body?: unknown }): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      signal,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch (err) {
    if (isAbortError(err)) throw err;
    throw new ConnectionError();
  }
  if (!res.ok) throw new ConnectionError(res.status);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

async function httpAsk(question: string, filters: ActiveFilter[], { conversationId, signal, onEvent }: AskOptions) {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/ask`, {
      method: 'POST',
      signal,
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify({ conversationId, question, filters: wireFilters(filters) }),
    });
  } catch (err) {
    if (isAbortError(err)) throw err;
    throw new ConnectionError();
  }
  if (!res.ok || !res.body) throw new ConnectionError(res.status);

  for await (const { event, data } of readSse(res.body)) {
    const payload = JSON.parse(data);
    switch (event) {
      case 'step': onEvent?.({ type: 'step', step: payload.step, patentCount: payload.patentCount }); break;
      case 'sources': onEvent?.({ type: 'sources', citations: payload.citations, sources: payload.sources }); break;
      case 'delta': onEvent?.({ type: 'delta', text: payload.text }); break;
      case 'done': return payload as AssistantResponse;
      case 'error': throw new ConnectionError();
      // Eventos desconhecidos são ignorados (permite o backend evoluir sem quebrar o front).
    }
  }
  throw new ConnectionError(); // stream terminou sem "done"
}

/** Lê Server-Sent Events de um fetch (EventSource não serve: só faz GET). */
async function* readSse(body: ReadableStream<Uint8Array>) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    // stream: true segura um caractere multibyte (ex.: "ç") partido entre dois pedaços.
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
    let end: number;
    while ((end = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      let event = 'message';
      const data: string[] = [];
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim();
        else if (line.startsWith('data:')) data.push(line.slice(5).trimStart());
      }
      if (data.length) yield { event, data: data.join('\n') };
    }
  }
}

// ── Implementação mock ───────────────────────────────────────────────────────

async function mockAsk(question: string, filters: ActiveFilter[], { signal, onEvent }: AskOptions) {
  onEvent?.({ type: 'step', step: 1, patentCount: PORTFOLIO_SIZE });
  await sleep(700, signal);

  // Para demonstrar o estado de erro: desligue a rede ou pergunte algo com "simular erro".
  if (!navigator.onLine || normalize(question).includes('simular erro')) throw new ConnectionError();

  onEvent?.({ type: 'step', step: 2, patentCount: PORTFOLIO_SIZE });
  await sleep(1100, signal);

  const result = getMockAnswer(pickMockAnswer(question, filters), question);
  onEvent?.({ type: 'sources', citations: result.citations, sources: result.sources });
  onEvent?.({ type: 'step', step: 3, patentCount: PORTFOLIO_SIZE });

  for (const token of tokenize(result.answer)) {
    await sleep(30, signal);
    onEvent?.({ type: 'delta', text: token });
  }
  return result;
}

/** Escolhe a resposta pronta (só no mock; no backend real, quem decide é a busca semântica). */
function pickMockAnswer(question: string, filters: ActiveFilter[]): MockAnswerKey {
  const q = normalize(question);
  const statusFilter = filters.find((f) => f.kind === 'status')?.value;

  if (q.includes('exigencia') && (!statusFilter || statusFilter === 'exigencia')) return 'exigencias';
  if (!BIOFUEL_TERMS.some((term) => q.includes(term))) return 'noResult';

  // Um filtro que exclui as 3 patentes de exemplo também zera o resultado.
  const excluded = filters.some(
    (f) =>
      (f.kind === 'status' && !BIOFUEL_STATUSES.includes(f.value)) ||
      (f.kind === 'ipc' && !BIOFUEL_IPCS.includes(f.value)),
  );
  return excluded ? 'noResult' : 'biofuel';
}

// Termos já sem acento (a pergunta é normalizada antes da comparação).
const BIOFUEL_TERMS = ['biocombust', 'biodiesel', 'etanol', 'catalis', 'oleo', 'bagaco', 'transesterific'];
const BIOFUEL_STATUSES = ['concedida', 'em-exame'];
const BIOFUEL_IPCS = ['C10L', 'C12P', 'B01J'];

/** Minúsculas e sem acento: "Exigência" → "exigencia". */
const normalize = (s: string) => s.toLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu, '');

/** Quebra em palavras/espaços, mantendo **negrito** e [n] inteiros para não piscar markdown cru. */
const tokenize = (text: string) => text.match(/\*\*[^*]+\*\*|\[\d+\]|\s+|[^\s[*]+|./g) ?? [];

async function mockDelay<T>(ms: number, signal: AbortSignal | undefined, make: () => T): Promise<T> {
  await sleep(ms, signal);
  return make();
}

function sleep(ms: number, signal?: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const abort = () => { clearTimeout(timer); reject(new DOMException('Geração interrompida', 'AbortError')); };
    if (signal?.aborted) return abort();
    const timer = setTimeout(() => { signal?.removeEventListener('abort', abort); resolve(); }, ms);
    signal?.addEventListener('abort', abort, { once: true });
  });
}
