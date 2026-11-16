import type { KeyboardEvent, Ref } from 'react';
import { ArrowUp, Info, SlidersHorizontal, Square } from 'lucide-react';
import { ActiveFilterTag } from '../ui/ActiveFilterTag';
import { FilterChip } from '../ui/FilterChip';
import { FILTER_LABELS, FILTER_OPTIONS } from '../../config/filters';
import type { ActiveFilter, FilterKind } from '../../types';

type ComposerProps = {
  value: string;
  onChange: (v: string) => void;
  onSubmit: () => void;
  filters: ActiveFilter[];
  onFiltersChange: (f: ActiveFilter[]) => void;
  generating?: boolean;
  onStop?: () => void;
  size: 'lg' | 'md';
  inputRef?: Ref<HTMLTextAreaElement>;
};

const KINDS: FilterKind[] = ['status', 'ipc', 'periodo'];

/**
 * Decide se a tecla pressionada no campo deve enviar a pergunta.
 * Regra do documento: "Enter envia · Shift + Enter quebra a linha".
 */
function shouldSubmit(e: KeyboardEvent<HTMLTextAreaElement>, value: string, generating: boolean): boolean {
  if (e.key !== 'Enter' || e.shiftKey) return false;
  if (e.nativeEvent.isComposing) return false; // confirmando acento/IME
  return !generating && value.trim().length > 0;
}

export function Composer({
  value, onChange, onSubmit, filters, onFiltersChange, generating = false, onStop, size, inputRef,
}: ComposerProps) {
  const canSend = value.trim().length > 0 && !generating;

  const toggleFilter = (kind: FilterKind, optionValue: string) => {
    const current = filters.find((f) => f.kind === kind);
    const rest = filters.filter((f) => f.kind !== kind);
    if (current?.value === optionValue) return onFiltersChange(rest);
    const opt = FILTER_OPTIONS[kind].find((o) => o.value === optionValue)!;
    onFiltersChange([...rest, { kind, value: opt.value, tagLabel: opt.tagLabel }]);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (shouldSubmit(e, value, generating)) {
      e.preventDefault();
      onSubmit();
    }
  };

  return (
    <div className="w-full">
      {filters.length > 0 && (
        <div className="mb-2 flex flex-wrap items-center gap-2 text-sm text-text-secondary">
          <span>Filtrando por</span>
          {filters.map((f) => (
            <ActiveFilterTag
              key={f.kind}
              label={f.tagLabel}
              onRemove={() => onFiltersChange(filters.filter((x) => x.kind !== f.kind))}
            />
          ))}
          <button
            type="button"
            onClick={() => onFiltersChange([])}
            className="min-h-8 rounded-sm px-2 text-sm font-semibold text-brand-primary hover:underline"
          >
            Limpar filtros
          </button>
        </div>
      )}

      <div
        className={`rounded-lg border bg-bg-surface p-3 focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-focus-ring ${
          generating ? 'border-border-default bg-bg-subtle' : 'border-border-strong'
        }`}
      >
        <label className="sr-only" htmlFor="composer-input">Pergunta</label>
        <textarea
          id="composer-input"
          ref={inputRef}
          value={value}
          disabled={generating}
          rows={size === 'lg' ? 3 : 1}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={
            generating
              ? 'Aguarde a resposta para perguntar de novo'
              : size === 'lg'
                ? 'Pergunte sobre o portfólio de patentes da UFRJ…'
                : 'Pergunte mais sobre essas patentes…'
          }
          className="w-full resize-none bg-transparent text-base text-text-primary placeholder:text-text-muted focus-visible:outline-none disabled:cursor-not-allowed"
        />

        <div className="mt-2 flex items-center gap-2">
          <span className="flex items-center gap-1 text-sm text-text-secondary" aria-hidden={filters.length > 0}>
            <SlidersHorizontal size={14} strokeWidth={1.75} aria-hidden="true" />
            Filtrar
          </span>
          {KINDS.map((kind) => (
            <FilterChip
              key={kind}
              kind={kind}
              label={FILTER_LABELS[kind]}
              options={FILTER_OPTIONS[kind]}
              selected={filters.find((f) => f.kind === kind)?.value}
              disabled={generating}
              onSelect={(v) => toggleFilter(kind, v)}
            />
          ))}

          <div className="ml-auto">
            {generating ? (
              <button
                type="button"
                onClick={onStop}
                className="inline-flex min-h-8 items-center gap-2 rounded-md border border-brand-primary bg-bg-surface px-3 text-sm font-bold text-brand-primary hover:bg-bg-subtle"
              >
                <Square size={12} strokeWidth={1.75} fill="currentColor" aria-hidden="true" />
                Parar
              </button>
            ) : (
              <button
                type="button"
                disabled={!canSend}
                onClick={onSubmit}
                aria-label="Enviar pergunta"
                className="flex h-8 w-8 items-center justify-center rounded-md bg-brand-primary text-text-inverse hover:bg-brand-primary-hover disabled:cursor-not-allowed disabled:bg-bg-subtle disabled:text-text-muted"
              >
                <ArrowUp size={16} strokeWidth={1.75} aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      </div>

      <p className="mt-2 flex items-center justify-center gap-1 text-center text-xs font-normal text-text-muted">
        <Info size={12} strokeWidth={1.75} aria-hidden="true" />
        As respostas são geradas por IA a partir das patentes. Confira sempre a fonte.
      </p>
    </div>
  );
}
