type SourceChipProps = {
  n: number;
  patentNumber: string;
  section: string;
  compact?: boolean;
  active?: boolean;
  onClick?: () => void;
};

/** compact mostra só o final do nº; o aria-label é sempre completo. */
export function SourceChip({ n, patentNumber, section, compact, active, onClick }: SourceChipProps) {
  const shown = compact ? patentNumber.split(' ').slice(-1)[0] : patentNumber;
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={`Fonte ${n}: ${patentNumber}, ${section}`}
      className={`inline-flex min-h-8 items-center gap-2 rounded-md border px-2 text-xs hover:bg-bg-subtle ${
        active ? 'border-brand-primary bg-citation-bg' : 'border-border-strong bg-bg-surface'
      }`}
    >
      <span className="flex h-[22px] min-w-[22px] items-center justify-center rounded-sm bg-citation-bg px-1 font-bold text-citation-text">
        {n}
      </span>
      <span className="font-mono font-medium text-text-primary">{shown}</span>
    </button>
  );
}
