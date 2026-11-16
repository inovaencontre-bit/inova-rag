import {
  Archive, Ban, CircleCheck, CircleX, FileInput, Newspaper, Search, TriangleAlert, type LucideIcon,
} from 'lucide-react';
import type { PatentStatus } from '../../types';

const STATUS: Record<PatentStatus, { label: string; icon: LucideIcon; cls: string }> = {
  depositado: { label: 'Depositado', icon: FileInput, cls: 'bg-status-depositado-bg text-status-depositado-text' },
  publicado: { label: 'Publicado', icon: Newspaper, cls: 'bg-status-publicado-bg text-status-publicado-text' },
  'em-exame': { label: 'Em exame', icon: Search, cls: 'bg-status-em-exame-bg text-status-em-exame-text' },
  exigencia: { label: 'Exigência', icon: TriangleAlert, cls: 'bg-status-exigencia-bg text-status-exigencia-text' },
  concedida: { label: 'Concedida', icon: CircleCheck, cls: 'bg-status-concedida-bg text-status-concedida-text' },
  indeferida: { label: 'Indeferida', icon: CircleX, cls: 'bg-status-indeferida-bg text-status-indeferida-text' },
  arquivada: { label: 'Arquivada', icon: Archive, cls: 'bg-status-arquivada-bg text-status-arquivada-text' },
  extinta: { label: 'Extinta', icon: Ban, cls: 'bg-status-extinta-bg text-status-extinta-text' },
};

type StatusBadgeProps = { status: PatentStatus; size?: 'sm' | 'md' };

/** Ícone + texto + cor (nunca só cor). md = 28 px (cartões e ficha), sm = 22 px (tabelas). Não é interativo. */
export function StatusBadge({ status, size = 'md' }: StatusBadgeProps) {
  const { label, icon: Icon, cls } = STATUS[status];
  const dims = size === 'md' ? 'h-7 px-3 text-sm' : 'h-[22px] px-2 text-xs';
  return (
    <span className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full font-semibold ${dims} ${cls}`}>
      <Icon size={size === 'md' ? 14 : 12} strokeWidth={1.75} aria-hidden="true" />
      {/* Leitores de tela: "Status: Concedida" */}
      <span className="sr-only">Status: </span>
      {label}
    </span>
  );
}
