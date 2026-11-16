import type { ReactNode } from 'react';
import { ArrowDown, ArrowUp } from 'lucide-react';

export type Column<T> = {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  /** Se existir, a coluna é ordenável por este valor. */
  sortValue?: (row: T) => string | number;
  /** Classes das células do corpo (não do cabeçalho). */
  className?: string;
  /** Classes do cabeçalho da coluna (ex.: largura). */
  headerClassName?: string;
};

export type SortState = { key: string; dir: 'asc' | 'desc' };

type DataTableProps<T> = {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  sortBy?: SortState;
  onSort?: (key: string) => void;
  dense?: boolean;
  caption?: string;
};

/** Cabeçalho bg.subtle; linha em hover bg.subtle; coluna ordenada em azul com seta. */
export function DataTable<T>({ columns, rows, rowKey, sortBy, onSort, dense, caption }: DataTableProps<T>) {
  const sortCol = sortBy && columns.find((c) => c.key === sortBy.key);
  const sorted = sortCol?.sortValue
    ? [...rows].sort((a, b) => {
        const va = sortCol.sortValue!(a);
        const vb = sortCol.sortValue!(b);
        const cmp = va < vb ? -1 : va > vb ? 1 : 0;
        return sortBy!.dir === 'asc' ? cmp : -cmp;
      })
    : rows;
  const cell = dense ? 'px-4 py-3' : 'px-4 py-4';

  return (
    <div className="overflow-x-auto rounded-lg border border-border-default bg-bg-surface">
      <table className="w-full border-collapse text-left text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className="bg-bg-subtle">
          <tr>
            {columns.map((c) => {
              const active = sortBy?.key === c.key;
              const Arrow = sortBy?.dir === 'desc' ? ArrowDown : ArrowUp;
              return (
                <th
                  key={c.key}
                  scope="col"
                  aria-sort={active ? (sortBy!.dir === 'asc' ? 'ascending' : 'descending') : undefined}
                  className={`${cell} align-bottom text-xs font-semibold ${active ? 'text-brand-primary' : 'text-text-secondary'} ${c.headerClassName ?? ''}`}
                >
                  {c.sortValue && onSort ? (
                    <button
                      type="button"
                      onClick={() => onSort(c.key)}
                      className="-mx-1 inline-flex min-h-8 items-center gap-1 rounded-sm px-1 text-left font-semibold hover:underline"
                    >
                      {c.header}
                      {active && <Arrow size={12} strokeWidth={1.75} aria-hidden="true" />}
                    </button>
                  ) : (
                    c.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row) => (
            <tr key={rowKey(row)} className="border-t border-border-default hover:bg-bg-subtle">
              {columns.map((c) => (
                <td key={c.key} className={`${cell} align-top text-text-primary ${c.className ?? ''}`}>
                  {c.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
