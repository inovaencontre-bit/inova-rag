import { Calendar, Hash, HeartPulse, Leaf, type LucideIcon } from 'lucide-react';
import { LogoMark } from '../brand/Logo';
import { SUGGESTIONS } from '../../config/filters';

// Cada sugestão ganha um ícone numa pastilha colorida (tokens de status).
const TILES: { icon: LucideIcon; tile: string }[] = [
  { icon: Leaf, tile: 'bg-status-concedida-bg text-status-concedida-icon' },
  { icon: Hash, tile: 'bg-citation-bg text-citation-text' },
  { icon: Calendar, tile: 'bg-status-exigencia-bg text-status-exigencia-icon' },
  { icon: HeartPulse, tile: 'bg-status-em-exame-bg text-status-em-exame-icon' },
];

type HomeScreenProps = { userName: string; onPick: (question: string) => void };

export function HomeScreen({ userName, onPick }: HomeScreenProps) {
  return (
    <div className="mx-auto w-full max-w-chat">
      <LogoMark size={36} />
      <h1 className="mt-4 font-display text-3xl text-text-primary">
        Olá, {userName}. O que vamos encontrar hoje?
      </h1>
      <p className="mt-3 text-base text-text-secondary">
        Eu busco nas patentes da UFRJ pelo sentido da sua pergunta, explico em linguagem simples,
        mostro o status atualizado pela RPI e cito a fonte oficial em toda resposta.
      </p>

      <h2 className="mt-8 text-xs font-semibold uppercase tracking-wide text-text-muted">Para começar</h2>
      <ul className="mt-3 grid grid-cols-2 gap-3">
        {SUGGESTIONS.map((q, i) => {
          const { icon: Icon, tile } = TILES[i];
          return (
            <li key={q}>
              <button
                type="button"
                onClick={() => onPick(q)}
                className="flex h-full w-full items-start gap-3 rounded-lg border border-border-default bg-bg-surface p-4 text-left text-sm font-semibold text-text-primary shadow-sm hover:border-border-strong hover:shadow-md"
              >
                <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-md ${tile}`} aria-hidden="true">
                  <Icon size={16} strokeWidth={1.75} />
                </span>
                {q}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
