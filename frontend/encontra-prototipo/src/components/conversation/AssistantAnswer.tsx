import { useState, type ReactNode } from 'react';
import { Check, Copy, CornerDownRight, RefreshCw, Search, ThumbsDown, ThumbsUp } from 'lucide-react';
import type { AssistantResponse, Citation, Patent } from '../../types';
import { NodesIllustration } from '../brand/NodesIllustration';
import { DeadlineTable } from './DeadlineTable';
import { CitationMarker } from '../ui/CitationMarker';
import { PatentCard } from '../ui/PatentCard';
import { SourceChip } from '../ui/SourceChip';

type AssistantAnswerProps = {
  markdown: string;
  citations: Citation[];
  patents?: Patent[];
  table?: AssistantResponse['table'];
  followUps: string[];
  activeN?: number;
  /** Nº da patente com a ficha aberta (cartão fica selecionado). */
  selectedPatent?: string;
  /** Texto ainda chegando: mostra só o texto, sem cartões nem ações. */
  streaming?: boolean;
  /** Nada encontrado: ilustração de nós + sugestões que buscam direto. */
  empty?: boolean;
  onCitationClick: (n: number) => void;
  onOpenSheet?: (patent: Patent) => void;
  onFollowUp?: (q: string) => void;
  /** Envia uma pergunta direto (usado pelas sugestões do estado vazio). */
  onAsk?: (q: string) => void;
  onFeedback?: (v: 'up' | 'down') => void;
  onCopy?: () => void;
  onRegenerate?: () => void;
};

/** Sem balão. Renderiza parágrafos, listas "- " e **negrito**; [n] vira CitationMarker; tabela de prazos. */
export function AssistantAnswer({
  markdown, citations, patents, table, followUps, activeN, selectedPatent, streaming, empty,
  onCitationClick, onOpenSheet, onFollowUp, onAsk, onFeedback, onCopy, onRegenerate,
}: AssistantAnswerProps) {
  const [copied, setCopied] = useState(false);
  const [vote, setVote] = useState<'up' | 'down'>();

  const inline = (text: string): ReactNode[] =>
    text.split(/(\*\*[^*]+\*\*|\[\d+\])/g).map((part, i) => {
      const bold = part.match(/^\*\*(.+)\*\*$/);
      if (bold) return <strong key={i} className="font-bold">{bold[1]}</strong>;
      const cite = part.match(/^\[(\d+)\]$/);
      const c = cite && citations.find((x) => x.n === Number(cite[1]));
      if (c) return <CitationMarker key={i} {...c} active={c.n === activeN} onClick={() => onCitationClick(c.n)} />;
      return part;
    });

  const blocks = markdown.split(/\n{2,}/).map((block, i) => {
    const lines = block.split('\n');
    if (lines.every((l) => l.startsWith('- '))) {
      return <ul key={i} className="list-disc pl-6">{lines.map((l, j) => <li key={j}>{inline(l.slice(2))}</li>)}</ul>;
    }
    return <p key={i}>{inline(block)}</p>;
  });

  const copy = async () => {
    try { await navigator.clipboard.writeText(markdown.replace(/\[\d+\]/g, '')); } catch { /* sem permissão: ignora */ }
    onCopy?.();
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };

  const iconBtn = 'flex h-8 w-8 items-center justify-center rounded-md text-text-secondary hover:bg-bg-subtle';

  const text = <div className="flex flex-col gap-3 text-base text-text-primary">{blocks}</div>;

  if (streaming) {
    return <div aria-live="polite" aria-busy="true">{text}</div>;
  }

  if (empty) {
    return (
      <div className="flex items-start gap-4" aria-live="polite">
        <NodesIllustration variant="waiting" size={56} />
        <div className="flex flex-col gap-3">
          {text}
          <ul className="flex flex-wrap gap-2" aria-label="Buscas sugeridas">
            {followUps.map((q) => (
              <li key={q}>
                <button
                  type="button"
                  onClick={() => onAsk?.(q)}
                  className="inline-flex min-h-8 items-center gap-1 rounded-full border border-brand-primary bg-bg-surface px-3 text-sm font-semibold text-brand-primary hover:bg-citation-bg"
                >
                  <Search size={14} strokeWidth={1.75} aria-hidden="true" />
                  {q}
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4" aria-live="polite">
      {text}

      {table?.kind === 'deadlines' && (
        <DeadlineTable rows={table.rows} citations={citations} activeN={activeN} onCitationClick={onCitationClick} />
      )}

      {/* Resposta em tabela não repete os cartões. */}
      {!table && patents && patents.length > 0 && (
        <ul className="flex flex-col gap-3">
          {patents.map((p) => (
            <li key={p.number}>
              <PatentCard
                patent={p}
                citation={citations.find((c) => c.patentNumber === p.number)?.n}
                selected={p.number === selectedPatent}
                onOpenSheet={() => onOpenSheet?.(p)}
              />
            </li>
          ))}
        </ul>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {citations.length > 0 && (
          <span className="text-sm font-semibold text-text-secondary">Fontes ({citations.length})</span>
        )}
        {citations.map((c) => (
          <SourceChip key={c.n} {...c} compact active={c.n === activeN} onClick={() => onCitationClick(c.n)} />
        ))}
        <div className="ml-auto flex items-center gap-1">
          <button type="button" onClick={copy} aria-label={copied ? 'Resposta copiada' : 'Copiar resposta'} className={iconBtn}>
            {copied ? <Check size={16} strokeWidth={1.75} aria-hidden="true" className="text-feedback-success" /> : <Copy size={16} strokeWidth={1.75} aria-hidden="true" />}
          </button>
          <button type="button" aria-label="Resposta útil" aria-pressed={vote === 'up'} onClick={() => { setVote('up'); onFeedback?.('up'); }} className={iconBtn}>
            <ThumbsUp size={16} strokeWidth={1.75} aria-hidden="true" fill={vote === 'up' ? 'currentColor' : 'none'} />
          </button>
          <button type="button" aria-label="Resposta não ajudou" aria-pressed={vote === 'down'} onClick={() => { setVote('down'); onFeedback?.('down'); }} className={iconBtn}>
            <ThumbsDown size={16} strokeWidth={1.75} aria-hidden="true" fill={vote === 'down' ? 'currentColor' : 'none'} />
          </button>
          <button type="button" aria-label="Gerar outra resposta" onClick={onRegenerate} className={iconBtn}>
            <RefreshCw size={16} strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
      </div>

      {followUps.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label="Perguntas de continuação">
          {followUps.map((q) => (
            <li key={q}>
              <button
                type="button"
                onClick={() => onFollowUp?.(q)}
                className="inline-flex min-h-8 items-center gap-1 rounded-full border border-brand-primary bg-bg-surface px-3 text-sm font-semibold text-brand-primary hover:bg-citation-bg"
              >
                <CornerDownRight size={14} strokeWidth={1.75} aria-hidden="true" />
                {q}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
