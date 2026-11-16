import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { MoreHorizontal, Pencil, Trash2 } from 'lucide-react';

type ConversationItemProps = {
  id: string;
  title: string;
  active: boolean;
  onSelect: () => void;
  onRename: (title: string) => void;
  onDelete: () => void;
};

/**
 * Título em 1 linha com reticências. Hover: fundo bg.surface e aparece o menu.
 * Ativo: nó azul + negrito (não depende só de cor). Renomeando: Enter salva, Esc cancela.
 */
export function ConversationItem({ id, title, active, onSelect, onRename, onDelete }: ConversationItemProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [draft, setDraft] = useState(title);
  const root = useRef<HTMLLIElement>(null);
  const menuBtn = useRef<HTMLButtonElement>(null);
  const firstItem = useRef<HTMLButtonElement>(null);
  const menuId = `conv-menu-${id}`;

  useEffect(() => {
    if (!menuOpen) return;
    firstItem.current?.focus();
    const onDown = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setMenuOpen(false); };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [menuOpen]);

  const closeMenu = () => { setMenuOpen(false); menuBtn.current?.focus(); };

  const onMenuKey = (e: KeyboardEvent) => {
    if (e.key === 'Escape') { e.preventDefault(); closeMenu(); return; }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    const items = [...(root.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]') ?? [])];
    const i = items.indexOf(document.activeElement as HTMLButtonElement);
    items[(i + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length]?.focus();
  };

  const finishRename = (save: boolean) => {
    const next = draft.trim();
    if (save && next && next !== title) onRename(next);
    setDraft(title);
    setRenaming(false);
  };

  if (renaming) {
    return (
      <li className="px-1 py-0.5">
        <label className="sr-only" htmlFor={`rename-${id}`}>Novo nome da conversa</label>
        <input
          id={`rename-${id}`}
          autoFocus
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onFocus={(e) => e.target.select()}
          onKeyDown={(e) => {
            if (e.key === 'Enter') { e.preventDefault(); finishRename(true); }
            if (e.key === 'Escape') { e.preventDefault(); finishRename(false); }
          }}
          onBlur={() => finishRename(true)}
          className="min-h-8 w-full rounded-md border-2 border-brand-primary bg-bg-surface px-2 text-sm text-text-primary focus-visible:outline-none"
        />
      </li>
    );
  }

  return (
    <li ref={root} className="group relative">
      <button
        type="button"
        aria-current={active ? 'page' : undefined}
        onClick={onSelect}
        className={`flex min-h-8 w-full items-center gap-2 rounded-md py-2 pl-2 pr-9 text-left text-sm hover:bg-bg-surface ${
          active ? 'bg-bg-surface font-bold text-brand-primary' : 'text-text-primary'
        }`}
      >
        {active && <span className="h-2 w-2 shrink-0 rounded-sm bg-brand-primary" aria-hidden="true" />}
        <span className="truncate">{title}</span>
      </button>

      <button
        ref={menuBtn}
        type="button"
        aria-label={`Mais ações para ${title}`}
        aria-haspopup="menu"
        aria-expanded={menuOpen}
        aria-controls={menuOpen ? menuId : undefined}
        onClick={() => setMenuOpen((o) => !o)}
        className={`absolute right-1 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-md text-text-secondary hover:bg-bg-subtle focus-visible:opacity-100 group-hover:opacity-100 ${
          active || menuOpen ? 'opacity-100' : 'opacity-0'
        }`}
      >
        <MoreHorizontal size={16} strokeWidth={1.75} aria-hidden="true" />
      </button>

      {menuOpen && (
        <div
          id={menuId}
          role="menu"
          aria-label={`Ações para ${title}`}
          onKeyDown={onMenuKey}
          className="absolute right-0 top-full z-20 mt-1 w-40 rounded-md border border-border-default bg-bg-surface p-1 shadow-md"
        >
          <button
            ref={firstItem}
            type="button"
            role="menuitem"
            onClick={() => { setMenuOpen(false); setDraft(title); setRenaming(true); }}
            className="flex min-h-8 w-full items-center gap-2 rounded-sm px-2 text-left text-sm text-text-primary hover:bg-bg-subtle"
          >
            <Pencil size={14} strokeWidth={1.75} aria-hidden="true" />
            Renomear
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => { setMenuOpen(false); onDelete(); }}
            className="flex min-h-8 w-full items-center gap-2 rounded-sm px-2 text-left text-sm text-feedback-danger hover:bg-bg-subtle"
          >
            <Trash2 size={14} strokeWidth={1.75} aria-hidden="true" />
            Excluir
          </button>
        </div>
      )}
    </li>
  );
}
