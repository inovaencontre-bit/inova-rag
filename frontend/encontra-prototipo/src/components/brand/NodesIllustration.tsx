/**
 * Ilustração de linha do Encontra.
 * - "waiting" (EmptyState): nós soltos, linhas tracejadas e o ponto amarelo esperando a conexão.
 * - "connected" (login): universidade, indústria e sociedade ligadas ao ponto de encontro.
 */
export function NodesIllustration({ variant, size = 64 }: { variant: 'waiting' | 'connected'; size?: number }) {
  if (variant === 'waiting') {
    return (
      <svg width={size} height={size * 0.75} viewBox="0 0 80 60" fill="none" aria-hidden="true">
        <g strokeWidth="1.5" strokeDasharray="3 3" style={{ stroke: 'var(--color-border-strong)' }}>
          <path d="M40 28 L14 44" />
          <path d="M40 28 L66 44" />
        </g>
        <rect x="34" y="3" width="12" height="12" rx="3" strokeWidth="2" style={{ stroke: 'var(--color-border-strong)', fill: 'var(--color-bg-surface)' }} />
        <rect x="35" y="23" width="10" height="10" rx="2.5" strokeWidth="1.5" style={{ fill: 'var(--illus-yellow)', stroke: 'var(--color-text-primary)' }} />
        <rect x="5" y="38" width="15" height="15" rx="3.5" strokeWidth="2" style={{ stroke: 'var(--color-brand-primary)', fill: 'var(--color-bg-surface)' }} />
        <rect x="60" y="38" width="15" height="15" rx="3.5" strokeWidth="2" style={{ stroke: 'var(--color-brand-accent)', fill: 'var(--color-bg-surface)' }} />
      </svg>
    );
  }

  // Coordenadas do centro de cada nó grande.
  const uni = { x: 115, y: 70 };
  const ind = { x: 455, y: 75 };
  const soc = { x: 300, y: 285 };
  const hub = { x: 300, y: 150 };
  const loose = [
    { x: 185, y: 25, to: uni }, { x: 40, y: 140, to: uni },
    { x: 405, y: 25, to: ind }, { x: 565, y: 150, to: ind },
    { x: 190, y: 270, to: soc }, { x: 250, y: 310, to: soc },
  ];
  const label = { fontSize: 15, fontWeight: 700, style: { fill: 'var(--color-text-primary)' } };

  return (
    <svg viewBox="0 0 600 320" className="h-auto w-full max-w-[600px]" role="img" aria-label="Universidade, indústria e sociedade ligadas a um ponto de encontro">
      <g strokeWidth="1.5" strokeDasharray="3 4" style={{ stroke: 'var(--color-border-strong)' }} opacity="0.6">
        {loose.map((n) => <line key={`${n.x}-${n.y}`} x1={n.x} y1={n.y} x2={n.to.x} y2={n.to.y} />)}
      </g>
      <g strokeWidth="1.5" style={{ stroke: 'var(--color-border-strong)' }}>
        <line x1={uni.x} y1={uni.y} x2={hub.x} y2={hub.y} />
        <line x1={ind.x} y1={ind.y} x2={hub.x} y2={hub.y} />
        <line x1={soc.x} y1={soc.y} x2={hub.x} y2={hub.y} />
      </g>
      {loose.map((n) => (
        <rect key={`n-${n.x}-${n.y}`} x={n.x - 8} y={n.y - 8} width="16" height="16" rx="4" strokeWidth="1.5"
          style={{ stroke: 'var(--color-border-strong)', fill: 'var(--color-bg-surface)' }} />
      ))}
      <rect x={uni.x - 26} y={uni.y - 26} width="52" height="52" rx="10" style={{ fill: 'var(--color-brand-primary)' }} />
      <rect x={ind.x - 26} y={ind.y - 26} width="52" height="52" rx="10" style={{ fill: 'var(--illus-blue-light)' }} />
      <rect x={soc.x - 26} y={soc.y - 26} width="52" height="52" rx="10" style={{ fill: 'var(--illus-green)' }} />
      <rect x={hub.x - 17} y={hub.y - 17} width="34" height="34" rx="7" style={{ fill: 'var(--illus-yellow)' }} />
      <text x={uni.x + 36} y={uni.y + 5} {...label}>Universidade</text>
      <text x={ind.x - 48} y={ind.y + 48} {...label}>Indústria</text>
      <text x={soc.x + 38} y={soc.y + 5} {...label}>Sociedade</text>
    </svg>
  );
}
