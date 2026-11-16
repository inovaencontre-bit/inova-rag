import { forwardRef } from 'react';
import { ExternalLink } from 'lucide-react';
import type { Source } from '../../types';

type SourceItemProps = Source & { active?: boolean };

/** Seção de origem em etiqueta: Reivindicação em verde (é o que protege); Resumo e Relatório descritivo em neutro. */
const sectionClass = (section: string) =>
  section.toLowerCase().startsWith('reivindica')
    ? 'bg-status-concedida-bg text-status-concedida-text'
    : 'bg-bg-subtle text-text-secondary';

export const SourceItem = forwardRef<HTMLLIElement, SourceItemProps>(function SourceItem(
  { n, patentNumber, title, section, excerpt, highlight, inpiUrl, active },
  ref,
) {
  const [start, end] = highlight;
  return (
    <li
      ref={ref}
      aria-current={active ? 'true' : undefined}
      className={`rounded-lg border bg-bg-surface p-4 shadow-sm ${
        active ? 'border-2 border-brand-primary' : 'border-border-default'
      }`}
    >
      <div className="flex items-center gap-2">
        <span className="flex h-[22px] min-w-[22px] items-center justify-center rounded-sm bg-citation-bg px-1 text-xs font-bold text-citation-text">
          {n}
        </span>
        <span className="font-mono text-xs font-medium text-text-primary">{patentNumber}</span>
        <span className={`rounded-sm px-2 py-0.5 text-xs font-semibold ${sectionClass(section)}`}>{section}</span>
      </div>
      <h3 className="mt-2 text-sm font-bold text-text-primary">{title}</h3>
      <blockquote className="mt-3 rounded-md bg-bg-subtle p-3 text-sm text-text-secondary">
        “{excerpt.slice(0, start)}
        {end > start && (
          <mark className="rounded-sm bg-highlight-source px-0.5 text-text-primary">{excerpt.slice(start, end)}</mark>
        )}
        {excerpt.slice(end)}”
      </blockquote>
      <a
        href={inpiUrl}
        target="_blank"
        rel="noreferrer"
        className="mt-3 inline-flex min-h-8 items-center gap-1 rounded-md text-sm font-bold text-brand-primary hover:underline"
      >
        Abrir documento no INPI
        <ExternalLink size={14} strokeWidth={1.75} aria-hidden="true" />
        <span className="sr-only">(abre em nova aba)</span>
      </a>
    </li>
  );
});
