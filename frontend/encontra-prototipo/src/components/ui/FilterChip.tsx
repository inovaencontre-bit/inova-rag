import { useEffect, useId, useRef, useState } from 'react';
import { Check, ChevronDown } from 'lucide-react';
import type { FilterKind, FilterOption } from '../../types';

type FilterChipProps = {
  kind: FilterKind;
  label: string;
  selected?: string;
  options: FilterOption[];
  disabled?: boolean;
  onSelect: (value: string) => void;
};

/** Abre um menu de opções. Ativo: fundo de citação + ✓ (não depende só de cor). */
export function FilterChip({ kind, label, selected, options, disabled, onSelect }: FilterChipProps) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const active = selected !== undefined;

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { setOpen(false); trigger.current?.focus(); }
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  return (
    <div ref={root} className="relative" data-kind={kind}>
      <button
        ref={trigger}
        type="button"
        disabled={disabled}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => setOpen((o) => !o)}
        className={`inline-flex min-h-8 items-center gap-1 rounded-full border px-3 text-sm font-semibold disabled:cursor-not-allowed disabled:border-border-default disabled:bg-transparent disabled:text-text-muted ${
          active
            ? 'border-brand-primary bg-citation-bg text-citation-text'
            : 'border-border-strong bg-bg-surface text-text-primary hover:bg-bg-subtle'
        }`}
      >
        {active && <Check size={14} strokeWidth={1.75} aria-hidden="true" />}
        {label}
        {!active && <ChevronDown size={14} strokeWidth={1.75} aria-hidden="true" />}
      </button>

      {open && (
        <ul
          id={menuId}
          role="menu"
          aria-label={label}
          className="absolute bottom-full left-0 z-10 mb-2 min-w-48 rounded-md border border-border-default bg-bg-surface p-1 shadow-md"
        >
          {options.map((o) => {
            const on = o.value === selected;
            return (
              <li key={o.value} role="none">
                <button
                  type="button"
                  role="menuitemradio"
                  aria-checked={on}
                  onClick={() => { onSelect(o.value); setOpen(false); trigger.current?.focus(); }}
                  className="flex min-h-8 w-full items-center gap-2 rounded-sm px-2 text-left text-sm text-text-primary hover:bg-bg-subtle"
                >
                  <span className="flex w-4 justify-center" aria-hidden="true">
                    {on && <Check size={14} strokeWidth={1.75} />}
                  </span>
                  {o.label}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
