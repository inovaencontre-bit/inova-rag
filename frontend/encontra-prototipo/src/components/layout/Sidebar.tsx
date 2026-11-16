import { useState } from 'react';
import { Plus, Search, ShieldCheck } from 'lucide-react';
import { InovaMark, Logo } from '../brand/Logo';
import { EmptyState } from '../ui/EmptyState';
import { Skeleton } from '../ui/Skeleton';
import { ConversationItem } from './ConversationItem';

export type ConversationGroup = {
  label: string;
  items: { id: string; title: string }[];
};

type SidebarProps = {
  groups: ConversationGroup[];
  /** Histórico ainda carregando: mostra Skeleton em vez do EmptyState. */
  loading?: boolean;
  activeId?: string;
  onNew: () => void;
  onSelect: (id: string) => void;
  onRename: (id: string, title: string) => void;
  onDelete: (id: string) => void;
  onSearch?: (q: string) => void;
  user: { name: string; role: string };
};

const ICON = { strokeWidth: 1.75 } as const;

const normalize = (s: string) => s.toLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu, '');

/** Grupos Hoje, Ontem, Últimos 7 dias, Mais antigas. Vazio mostra EmptyState. */
export function Sidebar({ groups, loading, activeId, onNew, onSelect, onRename, onDelete, onSearch, user }: SidebarProps) {
  const [query, setQuery] = useState('');
  const initials = user.name.split(' ').map((p) => p[0]).slice(0, 2).join('');

  const q = normalize(query.trim());
  const visible = groups
    .map((g) => ({ ...g, items: g.items.filter((c) => normalize(c.title).includes(q)) }))
    .filter((g) => g.items.length > 0);
  const hasHistory = groups.some((g) => g.items.length > 0);

  const search = (value: string) => { setQuery(value); onSearch?.(value); };

  return (
    <aside className="flex min-h-0 w-sidebar flex-col border-r border-border-default bg-bg-sidebar">
      <div className="flex flex-col gap-4 p-4">
        <Logo />
        <button
          type="button"
          onClick={onNew}
          className="flex min-h-8 items-center justify-center gap-2 rounded-md bg-brand-primary px-4 py-3 text-sm font-bold text-text-inverse hover:bg-brand-primary-hover"
        >
          <Plus size={16} {...ICON} aria-hidden="true" />
          Nova conversa
        </button>
        <label className="relative block">
          <span className="sr-only">Buscar no histórico</span>
          <Search size={16} {...ICON} aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" />
          <input
            type="search"
            value={query}
            onChange={(e) => search(e.target.value)}
            placeholder="Buscar no histórico"
            className="min-h-8 w-full rounded-md border border-border-strong bg-bg-surface py-2 pl-9 pr-3 text-sm text-text-primary placeholder:text-text-muted"
          />
        </label>
      </div>

      <nav aria-label="Histórico de conversas" className="flex-1 overflow-y-auto px-2 pb-4">
        {loading ? (
          <div className="px-2 pt-2">
            <Skeleton variant="card" label="Carregando histórico" />
          </div>
        ) : !hasHistory ? (
          <EmptyState
            title="Ainda não há conversas"
            body={<>Suas perguntas ficam guardadas aqui, separadas por dia. Comece em "Nova conversa".</>}
          />
        ) : visible.length === 0 ? (
          <EmptyState
            title="Nada encontrado no histórico"
            body={<>Nenhuma conversa tem "{query.trim()}" no título. Tente outra palavra ou comece uma nova conversa.</>}
            action={{ label: 'Limpar busca', onClick: () => search('') }}
          />
        ) : (
          visible.map((g) => (
            <section key={g.label} className="mt-4 first:mt-0">
              <h2 className="px-2 pb-1 text-xs font-semibold uppercase tracking-wide text-text-muted">{g.label}</h2>
              <ul className="flex flex-col gap-0.5">
                {g.items.map((c) => (
                  <ConversationItem
                    key={c.id}
                    id={c.id}
                    title={c.title}
                    active={c.id === activeId}
                    onSelect={() => onSelect(c.id)}
                    onRename={(t) => onRename(c.id, t)}
                    onDelete={() => onDelete(c.id)}
                  />
                ))}
              </ul>
            </section>
          ))
        )}
      </nav>

      <footer className="flex flex-col gap-2 border-t border-border-default p-4">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-primary text-xs font-bold text-text-inverse" aria-hidden="true">
            {initials}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-bold text-text-primary">{user.name}</p>
            <p className="text-xs font-normal leading-4 text-text-muted">{user.role}</p>
          </div>
        </div>
        <div className="flex items-center justify-between gap-2 text-xs text-text-muted">
          <span className="inline-flex items-center gap-1 rounded-sm border border-border-strong bg-bg-surface px-2 py-1 text-text-secondary">
            <ShieldCheck size={12} {...ICON} aria-hidden="true" />
            Uso interno
          </span>
          <span className="flex items-center gap-2">
            por <InovaMark />
          </span>
        </div>
      </footer>
    </aside>
  );
}
