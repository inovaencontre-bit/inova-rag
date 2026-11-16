/**
 * Símbolo: três nós (universidade, indústria, sociedade) que se ligam a um ponto amarelo, o encontro.
 * Quadrados com cantos suaves. Cores de ilustração vêm de --illus-* (index.css).
 */
export function LogoMark({ size = 24 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <g strokeWidth="2" style={{ stroke: 'var(--color-border-strong)' }}>
        <path d="M20 10 V20 M20 20 L10 30 M20 20 L30 30" />
      </g>
      <rect x="15" y="1" width="10" height="10" rx="2.5" style={{ fill: 'var(--illus-green)' }} />
      <rect x="1" y="26" width="13" height="13" rx="3" style={{ fill: 'var(--color-brand-primary)' }} />
      <rect x="26" y="26" width="13" height="13" rx="3" style={{ fill: 'var(--illus-blue-light)' }} />
      <rect x="16" y="16" width="8" height="8" rx="2" style={{ fill: 'var(--illus-yellow)' }} />
    </svg>
  );
}

export function Logo({ tagline }: { tagline?: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <LogoMark size={28} />
      <span className="font-display text-xl font-extrabold text-brand-primary">encontra</span>
      {tagline && (
        <span className="ml-2 border-l border-border-default pl-3 text-sm font-semibold text-text-secondary">
          patentes da UFRJ
        </span>
      )}
    </div>
  );
}

/** Marca da InovaUFRJ em texto (o arquivo oficial do logo não está no projeto). Fica sobre placa branca. */
export function InovaMark() {
  return (
    <span className="inline-flex items-center rounded-sm bg-bg-surface px-2 py-1 font-display text-sm font-extrabold text-brand-primary">
      inovaUFRJ
    </span>
  );
}
