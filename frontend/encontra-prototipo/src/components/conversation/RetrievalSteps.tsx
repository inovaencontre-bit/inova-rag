import { Check, ChevronDown, ChevronUp } from 'lucide-react';
import type { RetrievalStep } from '../../api/assistant';

type RetrievalStepsProps = {
  step: RetrievalStep;
  patentCount: number;
  done?: boolean;
  /** Quantas patentes a resposta usou (linha colapsada). */
  usedCount?: number;
  expanded?: boolean;
  onToggle?: () => void;
};

/**
 * Atual: nó azul com pulso de 1,2 s e o ponto amarelo dentro. Concluída: verde com ✓. Pendente: contorno.
 * Ao terminar, colapsa em uma linha.
 */
export function RetrievalSteps({ step, patentCount, done, usedCount = 0, expanded, onToggle }: RetrievalStepsProps) {
  const labels = [
    'Entendendo a pergunta',
    `Buscando trechos em ${patentCount} patentes…`,
    'Escrevendo a resposta',
  ];

  if (done && !expanded) {
    return (
      <div className="flex items-center gap-2 text-sm text-text-secondary">
        <Node state="done" />
        Resposta baseada em {usedCount} {usedCount === 1 ? 'patente' : 'patentes'}
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={false}
          className="inline-flex min-h-8 items-center gap-1 rounded-md px-2 font-semibold text-brand-primary hover:bg-bg-subtle"
        >
          Ver etapas <ChevronDown size={14} strokeWidth={1.75} aria-hidden="true" />
        </button>
      </div>
    );
  }

  return (
    <div aria-live="polite">
      <ol className="flex flex-col gap-2">
        {labels.map((label, i) => {
          const n = i + 1;
          const state = done || n < step ? 'done' : n === step ? 'current' : 'pending';
          return (
            <li key={n} className={`flex items-center gap-3 text-sm ${state === 'current' ? 'font-bold text-text-primary' : 'text-text-secondary'}`}>
              <Node state={state} />
              {label}
              <span className="sr-only">
                {state === 'done' ? '(concluída)' : state === 'current' ? '(em andamento)' : '(pendente)'}
              </span>
            </li>
          );
        })}
      </ol>
      {done && (
        <button
          type="button"
          onClick={onToggle}
          aria-expanded
          className="mt-1 inline-flex min-h-8 items-center gap-1 rounded-md px-2 text-sm font-semibold text-brand-primary hover:bg-bg-subtle"
        >
          Ocultar etapas <ChevronUp size={14} strokeWidth={1.75} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

function Node({ state }: { state: 'done' | 'current' | 'pending' }) {
  if (state === 'done') {
    return (
      <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-sm bg-feedback-success text-text-inverse" aria-hidden="true">
        <Check size={12} strokeWidth={2.5} />
      </span>
    );
  }
  if (state === 'current') {
    return (
      <span className="animate-node-pulse flex h-4 w-4 shrink-0 items-center justify-center rounded-sm bg-brand-primary" aria-hidden="true">
        <span className="h-2 w-2 rounded-full" style={{ background: 'var(--illus-yellow)' }} />
      </span>
    );
  }
  return <span className="h-4 w-4 shrink-0 rounded-sm border-2 border-border-strong" aria-hidden="true" />;
}
