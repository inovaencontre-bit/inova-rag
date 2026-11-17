import { useCallback, useEffect, useRef, useState } from 'react';
import { LoginScreen } from './components/auth/LoginScreen';
import { AppShell } from './components/layout/AppShell';
import { Sidebar } from './components/layout/Sidebar';
import { Composer } from './components/composer/Composer';
import { HomeScreen } from './components/home/HomeScreen';
import { ConversationTurn, type Turn } from './components/conversation/ConversationTurn';
import { SourcesPanel } from './components/sources/SourcesPanel';
import { PatentSheet, type SheetTab } from './components/sheet/PatentSheet';
import { ConfirmDialog } from './components/ui/ConfirmDialog';
import { SampleDataBadge } from './components/ui/SampleDataBadge';
import { Skeleton } from './components/ui/Skeleton';
import { Toast, type ToastData } from './components/ui/Toast';
import {
  askAssistant, deleteConversation, getConversation, getPatentDetails, isAbortError, listConversations,
  renameConversation as apiRename, type ConversationSummary, USING_MOCK,
} from './api/assistant';
import { GROUP_ORDER, groupOf } from './lib/history';
import type { ActiveFilter, PatentDetails } from './types';

const AUTH_KEY = 'encontra:auth';

/** Login fica salvo só nesta aba (sessionStorage) para não pedir de novo a cada recarga. */
function readAuth() {
  try { return sessionStorage.getItem(AUTH_KEY) === '1'; } catch { return false; }
}

export default function App() {
  const [authed, setAuthed] = useState(readAuth);
  if (!authed) {
    return (
      <LoginScreen
        onLogin={() => {
          try { sessionStorage.setItem(AUTH_KEY, '1'); } catch { /* modo privado: segue sem lembrar */ }
          setAuthed(true);
        }}
      />
    );
  }
  return <Workspace />;
}

/** O 3º painel mostra as fontes de uma resposta ou a ficha de uma patente. */
type Panel =
  | { kind: 'sources'; turnId: string; n: number }
  | { kind: 'sheet'; number: string; tab: SheetTab; data?: PatentDetails };

const newTurn = (id: string, question: string): Turn => ({
  // patentCount chega no 1º evento "step"; 0 é só o valor antes disso.
  id, question, status: 'generating', step: 1, patentCount: 0, text: '', citations: [], sources: [],
});

const sameFilter = (a: ActiveFilter, b: ActiveFilter) => a.kind === b.kind && a.value === b.value;

function Workspace() {
  const [history, setHistory] = useState<ConversationSummary[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [threads, setThreads] = useState<Record<string, Turn[]>>({});
  const [currentId, setCurrentId] = useState<string | null>(null);
  const [loadingId, setLoadingId] = useState<string>();
  const [question, setQuestion] = useState('');
  const [filters, setFilters] = useState<ActiveFilter[]>([]);
  const [panel, setPanel] = useState<Panel>();
  const [toast, setToast] = useState<ToastData | null>(null);
  const [pendingDelete, setPendingDelete] = useState<ConversationSummary>();

  const abortRef = useRef<AbortController | null>(null);
  const loadRef = useRef<AbortController | null>(null);
  const savedFilters = useRef(new Map<string, ActiveFilter[]>());
  const threadsRef = useRef(threads);
  threadsRef.current = threads;
  const input = useRef<HTMLTextAreaElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const forceScroll = useRef(false);

  const turns = currentId ? threads[currentId] ?? [] : [];
  const generating = turns.some((t) => t.status === 'generating');
  const current = history.find((h) => h.id === currentId);

  const showToast = (t: Omit<ToastData, 'id'>) => setToast({ ...t, id: Date.now() });
  const closeToast = useCallback(() => setToast(null), []);

  /** Atualiza um turno, esteja ele em qualquer conversa. */
  const patch = (turnId: string, change: Partial<Turn> | ((t: Turn) => Partial<Turn>)) =>
    setThreads((all) => {
      const next: Record<string, Turn[]> = {};
      for (const [cid, ts] of Object.entries(all)) {
        next[cid] = ts.map((t) => (t.id === turnId ? { ...t, ...(typeof change === 'function' ? change(t) : change) } : t));
      }
      return next;
    });

  const run = async (conversationId: string, turnId: string, q: string) => {
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      const result = await askAssistant(q, filters, {
        conversationId,
        signal: ctrl.signal,
        onEvent: (e) => {
          if (e.type === 'step') patch(turnId, { step: e.step, patentCount: e.patentCount });
          else if (e.type === 'sources') patch(turnId, { citations: e.citations, sources: e.sources });
          else patch(turnId, (t) => ({ text: t.text + e.text }));
        },
      });
      patch(turnId, { status: 'done', result });
    } catch (err) {
      // Erro de conexão aparece como cartão no próprio turno (tela C do PDF), sem Toast:
      // erro de um item fica junto do item; Toast é para ações globais.
      patch(turnId, { status: isAbortError(err) ? 'stopped' : 'error' });
    } finally {
      if (abortRef.current === ctrl) abortRef.current = null;
    }
  };

  const ask = (q: string) => {
    const text = q.trim();
    if (!text || generating) return;
    const convId = currentId ?? crypto.randomUUID();
    const now = new Date().toISOString();
    // Conversa nova entra no topo de "Hoje"; uma existente sobe para o topo.
    setHistory((h) => [{ id: convId, title: h.find((c) => c.id === convId)?.title ?? text, updatedAt: now }, ...h.filter((c) => c.id !== convId)]);
    if (!currentId) setCurrentId(convId);
    const turnId = crypto.randomUUID();
    forceScroll.current = true; // quem acabou de perguntar vai até a pergunta, esteja onde estiver
    setThreads((all) => ({ ...all, [convId]: [...(all[convId] ?? []), newTurn(turnId, text)] }));
    setQuestion('');
    run(convId, turnId, text);
  };

  const retry = (turnId: string) => {
    const entry = Object.entries(threadsRef.current).find(([, ts]) => ts.some((t) => t.id === turnId));
    const turn = entry?.[1].find((t) => t.id === turnId);
    if (!entry || !turn || abortRef.current) return;
    patch(turnId, newTurn(turnId, turn.question));
    setPanel((p) => (p?.kind === 'sources' && p.turnId === turnId ? undefined : p));
    run(entry[0], turnId, turn.question);
  };

  /** Sai da conversa atual: para a geração, guarda os filtros e fecha o painel. */
  const leaveCurrent = () => {
    abortRef.current?.abort();
    loadRef.current?.abort();
    setLoadingId(undefined);
    if (currentId) savedFilters.current.set(currentId, filters);
    setPanel(undefined);
    setQuestion('');
  };

  const newConversation = (nextFilters: ActiveFilter[] = []) => {
    leaveCurrent();
    setCurrentId(null);
    setFilters(nextFilters);
  };

  const openConversation = (id: string) => {
    if (id === currentId) return;
    leaveCurrent();
    setCurrentId(id);
    setFilters(savedFilters.current.get(id) ?? []);
    if (threadsRef.current[id]) return;

    // Conversa antiga ainda não carregada: Skeleton enquanto busca.
    const ctrl = new AbortController();
    loadRef.current = ctrl;
    setLoadingId(id);
    getConversation(id, { signal: ctrl.signal })
      .then((c) => {
        setThreads((all) => ({
          ...all,
          [id]: c.turns.map((t, i) => ({
            ...newTurn(`${id}-${i}`, t.question), status: 'done' as const, step: 3 as const, result: t.response,
          })),
        }));
        setFilters(c.filters);
        setLoadingId(undefined);
      })
      .catch((err) => {
        if (isAbortError(err)) return;
        setLoadingId(undefined);
        showToast({ tone: 'danger', message: 'Não foi possível abrir a conversa.' });
      });
  };

  /** Renomeia na hora (otimista) e desfaz se o backend recusar. */
  const renameConversation = (id: string, title: string) => {
    const previous = history.find((c) => c.id === id)?.title;
    const setTitle = (t: string) => setHistory((h) => h.map((c) => (c.id === id ? { ...c, title: t } : c)));
    setTitle(title);
    apiRename(id, title).catch(() => {
      if (previous) setTitle(previous);
      showToast({
        tone: 'danger',
        message: 'Não foi possível renomear a conversa.',
        action: { label: 'Tentar de novo', onClick: () => renameConversation(id, title) },
      });
    });
  };

  const confirmDelete = async () => {
    if (!pendingDelete) return;
    const { id } = pendingDelete;
    setPendingDelete(undefined);
    try {
      await deleteConversation(id);
    } catch {
      showToast({ tone: 'danger', message: 'Não foi possível excluir a conversa.' });
      return;
    }
    setHistory((h) => h.filter((c) => c.id !== id));
    setThreads(({ [id]: _removed, ...rest }) => rest);
    savedFilters.current.delete(id);
    if (id === currentId) newConversation();
    showToast({ tone: 'success', message: 'Conversa excluída.' });
  };

  /** Ao remover um filtro, oferece "Desfazer". */
  const changeFilters = (next: ActiveFilter[]) => {
    const prev = filters;
    setFilters(next);
    const removed = prev.filter((f) => !next.some((n) => sameFilter(n, f)));
    if (removed.length === 1 && next.length < prev.length) {
      showToast({
        tone: 'info',
        message: `Filtro "${removed[0].tagLabel}" removido.`,
        action: { label: 'Desfazer', onClick: () => setFilters(prev) },
      });
    }
  };

  const openSheet = (number: string) =>
    setPanel((p) => (p?.kind === 'sheet' && p.number === number ? p : { kind: 'sheet', number, tab: 'historico' }));

  const askAboutPatent = (number: string) => {
    newConversation([{ kind: 'patente', value: number, tagLabel: `Patente: ${number}` }]);
    input.current?.focus();
  };

  const fillComposer = (q: string) => { setQuestion(q); input.current?.focus(); };

  // Histórico da sidebar.
  useEffect(() => {
    const ctrl = new AbortController();
    listConversations({ signal: ctrl.signal })
      .then(setHistory)
      .catch((err) => {
        if (!isAbortError(err)) showToast({ tone: 'danger', message: 'Não foi possível carregar o histórico.' });
      })
      .finally(() => { if (!ctrl.signal.aborted) setHistoryLoading(false); });
    return () => ctrl.abort();
  }, []);

  // Carrega a ficha quando muda a patente aberta.
  const sheetNumber = panel?.kind === 'sheet' ? panel.number : undefined;
  useEffect(() => {
    if (!sheetNumber) return;
    const ctrl = new AbortController();
    getPatentDetails(sheetNumber, { signal: ctrl.signal })
      .then((data) => setPanel((p) => (p?.kind === 'sheet' && p.number === sheetNumber ? { ...p, data } : p)))
      .catch((err) => {
        if (isAbortError(err)) return;
        setPanel(undefined);
        showToast({ tone: 'danger', message: 'Não foi possível abrir a ficha.' });
      });
    return () => ctrl.abort();
  }, [sheetNumber]);

  // Esc fecha o painel lateral. Menus e campos que tratam Esc chamam preventDefault antes.
  useEffect(() => {
    if (!panel) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !e.defaultPrevented && !pendingDelete) setPanel(undefined);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [panel, pendingDelete]);

  // Acompanha o texto chegando, mas só se a pessoa já estava perto do fim (não puxa quem rolou para cima).
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    if (forceScroll.current || el.scrollHeight - el.scrollTop - el.clientHeight < 160) el.scrollTop = el.scrollHeight;
    forceScroll.current = false;
  }, [turns]);

  const sourcesTurn = panel?.kind === 'sources' ? turns.find((t) => t.id === panel.turnId) : undefined;

  const panelNode =
    panel?.kind === 'sheet' ? (
      <PatentSheet
        patent={panel.data}
        tab={panel.tab}
        onTabChange={(tab) => setPanel({ ...panel, tab })}
        onAsk={() => askAboutPatent(panel.number)}
        onClose={() => setPanel(undefined)}
      />
    ) : panel?.kind === 'sources' && sourcesTurn ? (
      <SourcesPanel
        sources={sourcesTurn.result?.sources ?? sourcesTurn.sources}
        activeN={panel.n}
        onClose={() => setPanel(undefined)}
      />
    ) : undefined;

  const byRecent = [...history].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  const groups = GROUP_ORDER.map((label) => ({ label, items: byRecent.filter((h) => groupOf(h.updatedAt) === label) }));

  return (
    <>
      <AppShell
        sidebar={
          <Sidebar
            groups={groups}
            loading={historyLoading}
            activeId={currentId ?? undefined}
            onNew={() => newConversation()}
            onSelect={openConversation}
            onRename={renameConversation}
            onDelete={(id) => setPendingDelete(history.find((h) => h.id === id))}
            user={{ name: 'Ana Ribeiro', role: 'Analista de Transferência de Tecnologia' }}
          />
        }
        panel={panelNode}
      >
        <header className="flex items-center justify-between gap-4 border-b border-border-default bg-bg-surface px-6 py-3">
          <h1 className="truncate text-sm font-bold">{current?.title ?? 'Nova conversa'}</h1>
          {USING_MOCK && <SampleDataBadge />}
        </header>

        <div ref={scroller} className="flex-1 overflow-y-auto px-6 pt-8">
          {loadingId ? (
            <div className="mx-auto w-full max-w-chat">
              <Skeleton variant="answer" label="Carregando conversa" />
            </div>
          ) : currentId ? (
            <div className="mx-auto flex w-full max-w-chat flex-col gap-8 pb-6">
              {turns.map((t) => (
                <ConversationTurn
                  key={t.id}
                  turn={t}
                  activeN={panel?.kind === 'sources' && panel.turnId === t.id ? panel.n : undefined}
                  selectedPatent={sheetNumber}
                  onCitationClick={(n) => setPanel({ kind: 'sources', turnId: t.id, n })}
                  onOpenSheet={(p) => openSheet(p.number)}
                  onFollowUp={fillComposer}
                  onAsk={ask}
                  onToggleSteps={() => patch(t.id, { stepsOpen: !t.stepsOpen })}
                  onRetry={() => retry(t.id)}
                />
              ))}
            </div>
          ) : (
            <div className="pt-4">
              <HomeScreen userName="Ana" onPick={fillComposer} />
            </div>
          )}
        </div>

        <div className="relative mx-auto w-full max-w-chat px-6 pb-4 pt-2">
          {toast && (
            <div className="absolute bottom-full left-1/2 z-20 mb-2 w-max max-w-full -translate-x-1/2 px-6">
              <Toast toast={toast} onClose={closeToast} />
            </div>
          )}
          <Composer
            size={currentId ? 'md' : 'lg'}
            inputRef={input}
            value={question}
            onChange={setQuestion}
            onSubmit={() => ask(question)}
            filters={filters}
            onFiltersChange={changeFilters}
            generating={generating}
            onStop={() => abortRef.current?.abort()}
          />
        </div>
      </AppShell>

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        tone="danger"
        title="Excluir conversa?"
        body={<>A conversa <strong className="text-text-primary">{pendingDelete?.title}</strong> sai do seu histórico e não poderá ser recuperada.</>}
        confirmLabel="Excluir conversa"
        onConfirm={confirmDelete}
        onCancel={() => setPendingDelete(undefined)}
      />
    </>
  );
}
