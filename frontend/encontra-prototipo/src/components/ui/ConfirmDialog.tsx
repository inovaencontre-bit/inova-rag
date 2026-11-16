import { useEffect, useId, useRef, type ReactNode } from 'react';
import { Trash2 } from 'lucide-react';

type ConfirmDialogProps = {
  open: boolean;
  title: string;
  body: ReactNode;
  confirmLabel: string;
  tone: 'danger';
  onConfirm: () => void;
  onCancel: () => void;
};

/**
 * Usa <dialog> nativo com showModal(): prende o foco, fecha com Esc e devolve o foco
 * ao elemento que abriu. O foco começa em "Cancelar" (ação segura).
 */
export function ConfirmDialog({ open, title, body, confirmLabel, onConfirm, onCancel }: ConfirmDialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const bodyId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
      cancelRef.current?.focus();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      aria-describedby={bodyId}
      // Esc dispara "cancel": tratamos como Cancelar.
      onCancel={(e) => { e.preventDefault(); onCancel(); }}
      onClick={(e) => { if (e.target === ref.current) onCancel(); }}
      className="w-full max-w-md rounded-lg bg-bg-surface p-6 text-text-primary shadow-lg"
    >
      <div className="flex items-center gap-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-status-indeferida-bg text-feedback-danger" aria-hidden="true">
          <Trash2 size={18} strokeWidth={1.75} />
        </span>
        <h2 id={titleId} className="text-xl">{title}</h2>
      </div>
      <p id={bodyId} className="mt-3 text-sm text-text-secondary">{body}</p>
      <div className="mt-6 flex justify-end gap-2">
        <button
          ref={cancelRef}
          type="button"
          onClick={onCancel}
          className="min-h-9 rounded-md border border-border-strong bg-bg-surface px-4 text-sm font-bold text-text-primary hover:bg-bg-subtle"
        >
          Cancelar
        </button>
        <button
          type="button"
          onClick={onConfirm}
          className="min-h-9 rounded-md bg-feedback-danger px-4 text-sm font-bold text-text-inverse hover:opacity-90"
        >
          {confirmLabel}
        </button>
      </div>
    </dialog>
  );
}
