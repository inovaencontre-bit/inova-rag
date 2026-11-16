import { useRef, type KeyboardEvent } from 'react';

export type TabItem = { id: string; label: string; disabled?: boolean };

type TabsProps = {
  items: TabItem[];
  value: string;
  onChange: (id: string) => void;
  /** Prefixo dos ids, para ligar aba ↔ painel (aria-controls / aria-labelledby). */
  idPrefix: string;
  label: string;
};

/** role=tablist; setas ←/→, Home e End trocam de aba (pulando as desabilitadas). */
export function Tabs({ items, value, onChange, idPrefix, label }: TabsProps) {
  const refs = useRef(new Map<string, HTMLButtonElement>());

  const onKeyDown = (e: KeyboardEvent) => {
    const enabled = items.filter((t) => !t.disabled);
    const i = enabled.findIndex((t) => t.id === value);
    const next =
      e.key === 'ArrowRight' ? enabled[(i + 1) % enabled.length]
      : e.key === 'ArrowLeft' ? enabled[(i - 1 + enabled.length) % enabled.length]
      : e.key === 'Home' ? enabled[0]
      : e.key === 'End' ? enabled[enabled.length - 1]
      : undefined;
    if (!next) return;
    e.preventDefault();
    onChange(next.id);
    refs.current.get(next.id)?.focus();
  };

  return (
    <div role="tablist" aria-label={label} onKeyDown={onKeyDown} className="flex gap-1 border-b border-border-default">
      {items.map((t) => {
        const selected = t.id === value;
        return (
          <button
            key={t.id}
            ref={(el) => { if (el) refs.current.set(t.id, el); }}
            type="button"
            role="tab"
            id={`${idPrefix}-tab-${t.id}`}
            aria-selected={selected}
            aria-controls={`${idPrefix}-panel-${t.id}`}
            tabIndex={selected ? 0 : -1}
            disabled={t.disabled}
            onClick={() => onChange(t.id)}
            className={`-mb-px min-h-8 border-b-2 px-3 py-2 text-sm disabled:cursor-not-allowed disabled:text-text-muted ${
              selected
                ? 'border-brand-primary font-bold text-brand-primary'
                : 'border-transparent text-text-secondary hover:border-border-strong hover:text-text-primary'
            }`}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}
