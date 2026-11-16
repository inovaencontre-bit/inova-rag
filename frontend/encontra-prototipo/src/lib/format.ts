/** "2024-03-12" → "12/03/2024" (sem Date, para não sofrer com fuso horário). */
export const formatDate = (iso: string) => iso.split('-').reverse().join('/');

/** Soma dias a uma data ISO, em UTC. */
export function addDays(iso: string, days: number) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** ["A", "B", "C"] → "A, B e C". */
export function joinNames(names: string[]) {
  if (names.length <= 1) return names.join('');
  return `${names.slice(0, -1).join(', ')} e ${names[names.length - 1]}`;
}
