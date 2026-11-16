import { formatDate } from '../../lib/format';
import type { Dispatch, PatentStatus } from '../../types';

const STATUS_LABEL: Record<PatentStatus, string> = {
  depositado: 'Depositado', publicado: 'Publicado', 'em-exame': 'Em exame', exigencia: 'Exigência',
  concedida: 'Concedida', indeferida: 'Indeferida', arquivada: 'Arquivada', extinta: 'Extinta',
};

// Classes completas (o Tailwind só gera classes que aparecem inteiras no código).
const STATUS_NODE: Record<PatentStatus, string> = {
  depositado: 'bg-status-depositado-icon', publicado: 'bg-status-publicado-icon',
  'em-exame': 'bg-status-em-exame-icon', exigencia: 'bg-status-exigencia-icon',
  concedida: 'bg-status-concedida-icon', indeferida: 'bg-status-indeferida-icon',
  arquivada: 'bg-status-arquivada-icon', extinta: 'bg-status-extinta-icon',
};
const STATUS_TEXT: Record<PatentStatus, string> = {
  depositado: 'text-status-depositado-text', publicado: 'text-status-publicado-text',
  'em-exame': 'text-status-em-exame-text', exigencia: 'text-status-exigencia-text',
  concedida: 'text-status-concedida-text', indeferida: 'text-status-indeferida-text',
  arquivada: 'text-status-arquivada-text', extinta: 'text-status-extinta-text',
};

type StatusTimelineProps = { items: Dispatch[]; current: PatentStatus };

/** Mais recente primeiro. Os marcadores são os nós do motivo gráfico; só o status atual ganha cor e etiqueta. */
export function StatusTimeline({ items, current }: StatusTimelineProps) {
  const sorted = [...items].sort((a, b) => b.date.localeCompare(a.date));

  return (
    <ol className="relative flex flex-col gap-4">
      {/* Linha vertical que liga os nós */}
      <span className="absolute bottom-2 left-[7px] top-2 w-0.5 bg-border-default" aria-hidden="true" />
      {sorted.map((d, i) => {
        const isCurrent = i === 0;
        const title = d.code ? `${d.code} · ${d.description}` : d.description;
        const meta = [formatDate(d.date), d.rpi && `RPI ${d.rpi}`].filter(Boolean).join(' · ');
        return (
          <li key={`${d.date}-${d.code ?? 'dep'}`} className="relative flex gap-3">
            <span
              className={`relative mt-0.5 h-4 w-4 shrink-0 rounded-sm ${
                isCurrent ? STATUS_NODE[current] : 'border-2 border-border-strong bg-bg-surface'
              }`}
              aria-hidden="true"
            />
            {isCurrent ? (
              <div>
                <p className={`text-xs font-bold uppercase tracking-wide ${STATUS_TEXT[current]}`}>
                  Status atual · {STATUS_LABEL[current]}
                </p>
                <p className="text-sm font-bold text-text-primary">{title}</p>
                <p className="text-sm text-text-muted">{meta}</p>
              </div>
            ) : (
              <p className="text-sm text-text-primary">
                {title}
                <span className="ml-2 text-text-muted">{meta}</span>
              </p>
            )}
          </li>
        );
      })}
    </ol>
  );
}
