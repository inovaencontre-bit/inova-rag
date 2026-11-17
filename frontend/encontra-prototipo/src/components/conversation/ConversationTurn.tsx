import { CircleStop, WifiOff } from 'lucide-react';
import type { RetrievalStep } from '../../api/assistant';
import type { AssistantResponse, Citation, Patent, Source } from '../../types';
import { UserMessage } from '../ui/UserMessage';
import { AssistantAnswer } from './AssistantAnswer';
import { RetrievalSteps } from './RetrievalSteps';

export type Turn = {
  id: string;
  question: string;
  status: 'generating' | 'done' | 'stopped' | 'error';
  step: RetrievalStep;
  patentCount: number;
  /** Texto recebido até agora (streaming). */
  text: string;
  citations: Citation[];
  sources: Source[];
  result?: AssistantResponse;
  stepsOpen?: boolean;
};

type ConversationTurnProps = {
  turn: Turn;
  activeN?: number;
  selectedPatent?: string;
  onCitationClick: (n: number) => void;
  onOpenSheet: (p: Patent) => void;
  onFollowUp: (q: string) => void;
  onAsk: (q: string) => void;
  onToggleSteps: () => void;
  onRetry: () => void;
};

export function ConversationTurn({
  turn, activeN, selectedPatent, onCitationClick, onOpenSheet, onFollowUp, onAsk, onToggleSteps, onRetry,
}: ConversationTurnProps) {
  const { status, result } = turn;
  // "Sem resultado" não mostra a linha "Resposta baseada em 0 patentes" (tela B do PDF).
  const showSteps = status !== 'error' && !(status === 'done' && result?.empty);

  return (
    <section className="flex flex-col gap-4">
      <UserMessage>{turn.question}</UserMessage>

      {showSteps && (
        <RetrievalSteps
          step={turn.step}
          patentCount={turn.patentCount}
          done={status === 'done'}
          // Sem cartões de patente (o backend ainda manda patents vazio), conta as patentes distintas das fontes.
          usedCount={result ? result.patents.length || new Set(result.sources.map((s) => s.patentNumber)).size : undefined}
          expanded={turn.stepsOpen}
          onToggle={onToggleSteps}
        />
      )}

      {/* Antes do texto chegar: linhas de esqueleto sob as etapas (tela A do PDF). */}
      {status === 'generating' && !turn.text && (
        <div className="flex flex-col gap-2" aria-hidden="true">
          <span className="skeleton block h-3 w-3/5 rounded-sm" />
          <span className="skeleton block h-3 w-2/5 rounded-sm" />
        </div>
      )}

      {status === 'done' && result ? (
        <AssistantAnswer
          markdown={result.answer}
          citations={result.citations}
          patents={result.patents}
          table={result.table}
          followUps={result.followUps}
          empty={result.empty}
          activeN={activeN}
          selectedPatent={selectedPatent}
          onCitationClick={onCitationClick}
          onOpenSheet={onOpenSheet}
          onFollowUp={onFollowUp}
          onAsk={onAsk}
          onRegenerate={onRetry}
        />
      ) : (
        turn.text && (
          <AssistantAnswer
            streaming
            markdown={turn.text}
            citations={turn.citations}
            followUps={[]}
            activeN={activeN}
            onCitationClick={onCitationClick}
          />
        )
      )}

      {status === 'stopped' && (
        <p className="flex items-center gap-2 text-sm text-text-muted">
          <CircleStop size={14} strokeWidth={1.75} aria-hidden="true" />
          Você parou a resposta.
          <button type="button" onClick={onRetry} className="min-h-8 rounded-md px-2 font-semibold text-brand-primary hover:bg-bg-subtle">
            Gerar de novo
          </button>
        </p>
      )}

      {/* Erro de conexão: cartão junto da pergunta que falhou (tela C do PDF). */}
      {status === 'error' && (
        <div role="alert" className="flex items-center gap-3 rounded-lg border border-feedback-danger bg-bg-surface p-4">
          <WifiOff size={18} strokeWidth={1.75} aria-hidden="true" className="text-feedback-danger" />
          <div className="flex-1 text-sm">
            <p className="font-bold text-text-primary">Não consegui me conectar para responder.</p>
            <p className="text-text-secondary">Sua pergunta continua guardada. Verifique a internet e tente de novo.</p>
          </div>
          <button type="button" onClick={onRetry} className="min-h-8 rounded-md bg-brand-primary px-4 text-sm font-bold text-text-inverse hover:bg-brand-primary-hover">
            Tentar de novo
          </button>
        </div>
      )}
    </section>
  );
}
