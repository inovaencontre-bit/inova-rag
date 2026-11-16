import { X } from 'lucide-react';

type ActiveFilterTagProps = { label: string; onRemove: () => void };

/** Linha acima do campo. Botão × com aria-label. */
export function ActiveFilterTag({ label, onRemove }: ActiveFilterTagProps) {
  return (
    <span className="inline-flex min-h-8 items-center gap-1 rounded-full bg-citation-bg pl-3 pr-1 text-sm font-semibold text-citation-text">
      {label}
      <button
        type="button"
        onClick={onRemove}
        aria-label={`Remover filtro ${label}`}
        className="flex h-6 w-6 items-center justify-center rounded-full hover:bg-bg-surface"
      >
        <X size={14} strokeWidth={1.75} aria-hidden="true" />
      </button>
    </span>
  );
}
