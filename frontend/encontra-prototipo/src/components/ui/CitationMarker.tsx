type CitationMarkerProps = {
  n: number;
  patentNumber: string;
  section: string;
  active?: boolean;
  onClick: () => void;
};

/**
 * Alvo visual 22 px com área de toque de 32 px. A área extra é um ::before invisível,
 * então não empurra o texto ao redor (marcadores [1][2][3] ficam colados como no PDF).
 * Aberto = amarelo do destaque do trecho no painel.
 */
export function CitationMarker({ n, patentNumber, section, active, onClick }: CitationMarkerProps) {
  return (
    <span className="group relative mx-0.5 inline-block align-baseline">
      <button
        type="button"
        onClick={onClick}
        aria-label={`Fonte ${n}: ${patentNumber}, ${section}`}
        aria-pressed={active}
        className={`relative inline-flex h-[22px] min-w-[22px] items-center justify-center rounded-sm px-1 text-xs font-bold before:absolute before:-inset-[5px] before:content-[''] ${
          active
            ? 'bg-highlight-source text-text-primary'
            : 'bg-citation-bg text-citation-text hover:bg-brand-primary hover:text-text-inverse'
        }`}
      >
        {n}
      </button>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-2 hidden -translate-x-1/2 whitespace-nowrap rounded-md bg-text-primary px-3 py-2 text-xs text-text-inverse shadow-md group-focus-within:block group-hover:block"
      >
        <span className="block font-mono">{patentNumber}</span>
        <span className="block font-normal">{section}</span>
        <span className="block font-normal">Clique para ver o trecho</span>
      </span>
    </span>
  );
}
