import { ExternalLink, Leaf, MessageSquare, X } from 'lucide-react';
import { formatDate, joinNames } from '../../lib/format';
import type { PatentDetails } from '../../types';
import { Skeleton } from '../ui/Skeleton';
import { StatusBadge } from '../ui/StatusBadge';
import { Tabs } from '../ui/Tabs';
import { StatusTimeline } from './StatusTimeline';

export type SheetTab = 'resumo' | 'reivindicacoes' | 'historico';

type PatentSheetProps = {
  /** undefined = carregando. */
  patent?: PatentDetails;
  tab: SheetTab;
  onTabChange: (tab: SheetTab) => void;
  onAsk: () => void;
  onClose: () => void;
};

/** Painel de 480 px. Ação primária: Perguntar sobre esta patente. */
export function PatentSheet({ patent, tab, onTabChange, onAsk, onClose }: PatentSheetProps) {
  return (
    <aside aria-label="Ficha da patente" className="flex min-h-0 flex-col border-l border-border-default bg-bg-surface">
      <header className="flex items-center justify-between border-b border-border-default px-6 py-3">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-text-secondary">Ficha da patente</h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Fechar ficha da patente"
          className="flex h-8 w-8 items-center justify-center rounded-md text-text-secondary hover:bg-bg-subtle"
        >
          <X size={16} strokeWidth={1.75} aria-hidden="true" />
        </button>
      </header>

      {patent ? <SheetBody patent={patent} tab={tab} onTabChange={onTabChange} /> : <SheetLoading />}

      <footer className="border-t border-border-default px-6 py-4">
        <button
          type="button"
          onClick={onAsk}
          disabled={!patent}
          className="flex min-h-11 w-full items-center justify-center gap-2 rounded-md bg-brand-primary px-4 text-base font-bold text-text-inverse hover:bg-brand-primary-hover disabled:cursor-not-allowed disabled:bg-bg-subtle disabled:text-text-muted"
        >
          <MessageSquare size={18} strokeWidth={1.75} aria-hidden="true" />
          Perguntar sobre esta patente
        </button>
        <p className="mt-2 text-center text-xs font-normal text-text-muted">
          Abre uma nova conversa com esta patente como filtro.
        </p>
      </footer>
    </aside>
  );
}

function SheetBody({ patent, tab, onTabChange }: { patent: PatentDetails; tab: SheetTab; onTabChange: (t: SheetTab) => void }) {
  const dates = [
    { label: 'Depósito', value: patent.filedAt },
    { label: 'Publicação', value: patent.publishedAt },
    { label: 'Concessão', value: patent.grantedAt },
  ].filter((d): d is { label: string; value: string } => Boolean(d.value));

  const tabs = [
    { id: 'resumo', label: 'Resumo técnico' },
    {
      id: 'reivindicacoes',
      label: patent.claims.length ? 'Reivindicações' : 'Reivindicações (0)',
      disabled: patent.claims.length === 0,
    },
    { id: 'historico', label: 'Histórico de status' },
  ];
  // Se a aba escolhida estiver desabilitada nesta patente, cai no histórico.
  const current = tab === 'reivindicacoes' && patent.claims.length === 0 ? 'historico' : tab;

  return (
    <div className="flex-1 overflow-y-auto px-6 py-5">
      <h3 className="text-xl text-text-primary">{patent.title}</h3>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <span className="whitespace-nowrap font-mono text-sm text-text-primary">{patent.number}</span>
        <StatusBadge status={patent.status} />
        <a
          href={patent.inpiUrl}
          target="_blank"
          rel="noreferrer"
          className="ml-auto inline-flex min-h-8 items-center gap-1 rounded-md border border-brand-primary px-3 text-sm font-bold text-brand-primary hover:bg-citation-bg"
        >
          Ver no INPI
          <ExternalLink size={14} strokeWidth={1.75} aria-hidden="true" />
          <span className="sr-only">(abre em nova aba)</span>
        </a>
      </div>

      <section className="mt-5 rounded-lg bg-bg-sidebar p-4">
        <h4 className="flex items-center gap-2 text-sm font-bold text-brand-accent">
          <Leaf size={16} strokeWidth={1.75} aria-hidden="true" />
          Em linguagem simples
        </h4>
        <p className="mt-2 text-base text-text-primary">{patent.plainSummary}</p>
      </section>

      <dl className="mt-5 grid grid-cols-3 gap-x-4 gap-y-3 text-sm">
        {dates.map((d) => (
          <div key={d.label}>
            <dt className="text-xs text-text-secondary">{d.label}</dt>
            <dd className="text-text-primary">{formatDate(d.value)}</dd>
          </div>
        ))}
        <div className="col-start-1">
          <dt className="text-xs text-text-secondary">IPC</dt>
          <dd className="font-mono text-text-primary">{patent.ipc}</dd>
        </div>
        <div className="col-span-2">
          <dt className="text-xs text-text-secondary">Titular</dt>
          <dd className="text-text-primary">{patent.holder}</dd>
        </div>
        <div className="col-span-3">
          <dt className="text-xs text-text-secondary">Inventores</dt>
          <dd className="text-text-primary">{joinNames(patent.inventors)}</dd>
        </div>
      </dl>

      <div className="mt-6">
        <Tabs
          idPrefix="sheet"
          label="Seções da ficha"
          items={tabs}
          value={current}
          onChange={(id) => onTabChange(id as SheetTab)}
        />
        <div
          role="tabpanel"
          id={`sheet-panel-${current}`}
          aria-labelledby={`sheet-tab-${current}`}
          tabIndex={0}
          className="pt-4"
        >
          {current === 'resumo' && <p className="text-sm text-text-primary">{patent.technicalSummary}</p>}
          {current === 'reivindicacoes' && (
            <ol className="flex list-decimal flex-col gap-3 pl-5 text-sm text-text-primary">
              {patent.claims.map((c) => <li key={c}>{c}</li>)}
            </ol>
          )}
          {current === 'historico' && <StatusTimeline items={patent.history} current={patent.status} />}
        </div>
      </div>
    </div>
  );
}

/** Esqueleto enquanto a ficha carrega. */
function SheetLoading() {
  return (
    <div className="flex-1 px-6 py-5">
      <Skeleton variant="answer" label="Carregando ficha da patente" />
    </div>
  );
}
