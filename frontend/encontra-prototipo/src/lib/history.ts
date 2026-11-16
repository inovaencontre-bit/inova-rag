export type HistoryGroup = 'Hoje' | 'Ontem' | 'Últimos 7 dias' | 'Mais antigas';
export const GROUP_ORDER: HistoryGroup[] = ['Hoje', 'Ontem', 'Últimos 7 dias', 'Mais antigas'];

/** Em qual grupo da sidebar cai uma conversa, pela data da última atividade (dias de calendário locais). */
export function groupOf(updatedAt: string, now = new Date()): HistoryGroup {
  const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((startOfDay(now) - startOfDay(new Date(updatedAt))) / 86_400_000);
  if (days <= 0) return 'Hoje';
  if (days === 1) return 'Ontem';
  if (days <= 7) return 'Últimos 7 dias';
  return 'Mais antigas';
}
