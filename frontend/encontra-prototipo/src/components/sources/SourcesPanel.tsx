import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';
import type { Source } from '../../types';
import { SourceItem } from './SourceItem';

type SourcesPanelProps = { sources: Source[]; activeN?: number; onClose: () => void };

/** Rola até o item ativo ao abrir por citação. */
export function SourcesPanel({ sources, activeN, onClose }: SourcesPanelProps) {
  const refs = useRef(new Map<number, HTMLLIElement>());

  useEffect(() => {
    if (activeN === undefined) return;
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    refs.current.get(activeN)?.scrollIntoView({ block: 'nearest', behavior: reduce ? 'auto' : 'smooth' });
  }, [activeN]);

  return (
    <aside aria-label="Fontes desta resposta" className="flex min-h-0 flex-col border-l border-border-default bg-bg-app">
      <header className="flex items-start justify-between gap-3 border-b border-border-default bg-bg-surface px-4 py-3">
        <div>
          <h2 className="text-lg font-bold text-text-primary">Fontes desta resposta ({sources.length})</h2>
          <p className="text-sm text-text-secondary">
            Trechos usados na resposta, com a parte citada em{' '}
            <mark className="rounded-sm bg-highlight-source px-0.5 text-text-primary">destaque</mark>.
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Fechar painel de fontes"
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-text-secondary hover:bg-bg-subtle"
        >
          <X size={16} strokeWidth={1.75} aria-hidden="true" />
        </button>
      </header>
      <ul className="flex flex-1 flex-col gap-3 overflow-y-auto p-4">
        {sources.map((s) => (
          <SourceItem
            key={s.n}
            {...s}
            active={s.n === activeN}
            ref={(el) => {
              if (el) refs.current.set(s.n, el);
              else refs.current.delete(s.n);
            }}
          />
        ))}
      </ul>
    </aside>
  );
}
