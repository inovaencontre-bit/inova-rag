import type { ReactNode } from 'react';

type AppShellProps = { sidebar: ReactNode; children: ReactNode; panel?: ReactNode };

/** Grid 280 | 1fr | 480. O painel empurra a conversa (só ocupa coluna quando existe). */
export function AppShell({ sidebar, children, panel }: AppShellProps) {
  return (
    <div
      className="grid h-full"
      style={{
        gridTemplateColumns: `var(--width-sidebar) minmax(0, 1fr)${panel ? ' var(--width-panel)' : ''}`,
        gridTemplateRows: 'minmax(0, 1fr)',
      }}
    >
      {sidebar}
      <main className="flex min-h-0 min-w-0 flex-col bg-bg-app">{children}</main>
      {panel}
    </div>
  );
}
