import { useEffect } from 'react';
import { Check, Info, TriangleAlert, X } from 'lucide-react';

export type ToastData = {
  id: number;
  tone: 'success' | 'info' | 'danger';
  message: string;
  action?: { label: string; onClick: () => void };
};

const TONE = {
  success: { icon: Check, cls: 'border-border-default', iconCls: 'text-feedback-success' },
  info: { icon: Info, cls: 'border-border-default', iconCls: 'text-feedback-info' },
  danger: { icon: TriangleAlert, cls: 'border-feedback-danger', iconCls: 'text-feedback-danger' },
} as const;

type ToastProps = { toast: ToastData; onClose: () => void };

/** Canto inferior central da área de conversa, acima do campo. Some em 5 s; erros ficam até fechar. */
export function Toast({ toast, onClose }: ToastProps) {
  const { icon: Icon, cls, iconCls } = TONE[toast.tone];

  useEffect(() => {
    if (toast.tone === 'danger') return;
    const timer = window.setTimeout(onClose, 5000);
    return () => window.clearTimeout(timer);
  }, [toast.id, toast.tone, onClose]);

  return (
    <div
      role={toast.tone === 'danger' ? 'alert' : 'status'}
      className={`flex items-center gap-3 rounded-md border bg-bg-surface py-2 pl-4 pr-2 text-sm text-text-primary shadow-md ${cls}`}
    >
      <Icon size={16} strokeWidth={1.75} aria-hidden="true" className={`shrink-0 ${iconCls}`} />
      <span>{toast.message}</span>
      {toast.action && (
        <button
          type="button"
          onClick={() => { toast.action!.onClick(); onClose(); }}
          className="min-h-8 whitespace-nowrap rounded-md px-2 font-bold text-brand-primary hover:bg-bg-subtle"
        >
          {toast.action.label}
        </button>
      )}
      <button
        type="button"
        onClick={onClose}
        aria-label="Fechar aviso"
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-text-secondary hover:bg-bg-subtle"
      >
        <X size={14} strokeWidth={1.75} aria-hidden="true" />
      </button>
    </div>
  );
}
