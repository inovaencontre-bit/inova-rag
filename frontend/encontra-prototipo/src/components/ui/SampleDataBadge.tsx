import { Info } from 'lucide-react';

/** Selo obrigatório: os dados são mock. */
export function SampleDataBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-feedback-warning bg-status-exigencia-bg px-3 py-1 text-xs font-semibold text-status-exigencia-text">
      <Info size={12} strokeWidth={1.75} aria-hidden="true" />
      Exemplo ilustrativo · patentes fictícias
    </span>
  );
}
