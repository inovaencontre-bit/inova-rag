import type { ReactNode } from 'react';
import { NodesIllustration } from '../brand/NodesIllustration';

type EmptyStateProps = {
  illustration?: 'nodes';
  title: string;
  body: ReactNode;
  action?: { label: string; onClick: () => void };
};

/** Ilustração de nós e linhas + título + texto + ação opcional (botão secundário). */
export function EmptyState({ title, body, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center px-4 py-8 text-center">
      <NodesIllustration variant="waiting" size={72} />
      <p className="mt-4 text-base font-bold text-text-primary">{title}</p>
      <p className="mt-2 text-sm text-text-secondary">{body}</p>
      {action && (
        <button
          type="button"
          onClick={action.onClick}
          className="mt-4 inline-flex min-h-8 items-center rounded-md border border-brand-primary bg-bg-surface px-4 text-sm font-bold text-brand-primary hover:bg-citation-bg"
        >
          {action.label}
        </button>
      )}
    </div>
  );
}
