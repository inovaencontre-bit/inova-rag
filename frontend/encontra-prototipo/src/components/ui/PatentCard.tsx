import { ExternalLink, FileText } from 'lucide-react';
import type { Patent } from '../../types';
import { StatusBadge } from './StatusBadge';

type PatentCardProps = {
  patent: Patent;
  citation?: number;
  selected?: boolean;
  onOpenSheet: () => void;
};

/** Título, nº, resumo leigo, StatusBadge, IPC, Ver ficha, Ver no INPI. */
export function PatentCard({ patent, citation, selected, onOpenSheet }: PatentCardProps) {
  return (
    <article
      className={`rounded-lg border bg-bg-surface p-4 shadow-sm hover:shadow-md ${
        selected ? 'border-brand-primary ring-1 ring-brand-primary' : 'border-border-default'
      }`}
    >
      <div className="flex items-start gap-3">
        {citation !== undefined && (
          <span className="mt-0.5 flex h-[22px] min-w-[22px] shrink-0 items-center justify-center rounded-sm bg-citation-bg px-1 text-xs font-bold text-citation-text">
            {citation}
          </span>
        )}
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <h3 className="text-sm font-bold text-text-primary">{patent.title}</h3>
            <StatusBadge status={patent.status} />
          </div>
          <p className="mt-1 text-sm text-text-secondary">{patent.laySummary}</p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <span className="whitespace-nowrap font-mono text-xs font-medium text-text-primary">{patent.number}</span>
            <span className="rounded-sm bg-bg-subtle px-2 py-1 font-mono text-xs font-medium text-text-secondary">
              IPC {patent.ipc}
            </span>
            <div className="ml-auto flex items-center gap-1">
              <button
                type="button"
                onClick={onOpenSheet}
                aria-pressed={selected}
                className="inline-flex min-h-8 items-center gap-1 rounded-md px-2 text-sm font-bold text-brand-primary hover:bg-bg-subtle"
              >
                <FileText size={14} strokeWidth={1.75} aria-hidden="true" />
                Ver ficha
              </button>
              <a
                href={patent.inpiUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex min-h-8 items-center gap-1 rounded-md px-2 text-sm font-bold text-brand-primary hover:bg-bg-subtle"
              >
                Ver no INPI
                <ExternalLink size={14} strokeWidth={1.75} aria-hidden="true" />
                <span className="sr-only">(abre em nova aba)</span>
              </a>
            </div>
          </div>
        </div>
      </div>
    </article>
  );
}
