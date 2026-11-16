import type { ReactNode } from 'react';

/** Balão branco à direita. */
export function UserMessage({ children }: { children: ReactNode }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[85%] rounded-lg border border-border-default bg-bg-surface px-4 py-3 text-base text-text-primary shadow-sm">
        {children}
      </p>
    </div>
  );
}
