import { useState } from 'react';
import { formatDate } from '../../lib/format';
import type { Citation, DeadlineRow } from '../../types';
import { CitationMarker } from '../ui/CitationMarker';
import { DataTable, type Column, type SortState } from '../ui/DataTable';
import { StatusBadge } from '../ui/StatusBadge';

type DeadlineTableProps = {
  rows: DeadlineRow[];
  citations: Citation[];
  activeN?: number;
  onCitationClick: (n: number) => void;
};

/** Exigências com prazo de resposta. Prazo mais próximo em feedback.warning, sempre com a data escrita. */
export function DeadlineTable({ rows, citations, activeN, onCitationClick }: DeadlineTableProps) {
  const [sortBy, setSortBy] = useState<SortState>({ key: 'deadline', dir: 'asc' });
  const nearest = rows.reduce<string | undefined>((min, r) => (!min || r.deadline < min ? r.deadline : min), undefined);

  const columns: Column<DeadlineRow>[] = [
    {
      key: 'number',
      header: 'Nº do pedido',
      className: 'whitespace-nowrap font-mono text-xs font-medium',
      render: (r) => r.patentNumber,
      sortValue: (r) => r.patentNumber,
    },
    {
      key: 'title',
      header: 'Título',
      headerClassName: 'w-2/5',
      render: (r) => {
        const c = citations.find((x) => x.n === r.citation);
        return (
          <>
            {r.title}
            {c && <CitationMarker {...c} active={c.n === activeN} onClick={() => onCitationClick(c.n)} />}
          </>
        );
      },
    },
    { key: 'rpi', header: 'RPI', className: 'font-mono text-xs font-normal', render: (r) => r.rpi, sortValue: (r) => r.rpi },
    {
      key: 'date',
      header: 'Data',
      className: 'whitespace-nowrap',
      render: (r) => formatDate(r.publishedAt),
      sortValue: (r) => r.publishedAt,
    },
    {
      key: 'deadline',
      header: 'Prazo de resposta',
      className: 'whitespace-nowrap',
      sortValue: (r) => r.deadline,
      render: (r) =>
        r.deadline === nearest ? (
          <span className="font-bold text-feedback-warning">
            {formatDate(r.deadline)}
            <span className="block text-xs">mais urgente</span>
          </span>
        ) : (
          <span className="font-bold">{formatDate(r.deadline)}</span>
        ),
    },
    { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} size="sm" /> },
  ];

  const toggleSort = (key: string) =>
    setSortBy((s) => (s.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'asc' }));

  const byNearest = sortBy.key === 'deadline' && sortBy.dir === 'asc';

  return (
    <div className="flex flex-col gap-2">
      <DataTable
        dense
        caption="Pedidos com exigência técnica e prazo de resposta"
        columns={columns}
        rows={rows}
        rowKey={(r) => r.patentNumber}
        sortBy={sortBy}
        onSort={toggleSort}
      />
      <p className="text-xs font-normal text-text-muted">
        {byNearest && 'Ordenado pelo prazo mais próximo. '}Prazo = data de publicação na RPI + 90 dias.
      </p>
    </div>
  );
}
